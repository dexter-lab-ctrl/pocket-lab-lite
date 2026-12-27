"""Bounded projections of storage results. No storage access in this module."""
from datetime import datetime, timezone
from itertools import islice
import json
import time
from collections import deque

from storage_terminal import GUIDE, role, safe, size

PAGE = 8
FIELDS = """
status state outcome mode trigger run_id producer producer_id reservation_id reservation_state
producer_outcome operation_id transaction_id local_reservation_id domain_id workspace
plan_id receipt_id proposal_id approval_id approval_required_for_mutation
stage event sequence updated_at sample_count admission_mode measurement_role required_bytes
required_inodes peak_bytes peak_inodes released_bytes released_inodes retained_digest
abandonment_digest successful_completion_established disposition_id terminal_digest
action advisory_action recovery_required artifact_id artifact_class artifact_type producer_run_id run_identity
producer_owner ownership protection disposition proposed_storage_tier lifecycle_state
review_due operator_approval_required reference_complete operation_supported
qualification_granted operational_trust promotion_supported sbom_association
regeneration_verified_at_completion artifact_bytes archive_bytes observed_at created_at
completed_at expires_at reference location provider configured capability confidence
measurement_status inode_free inode_total free_bytes pressure supported execution_authorization
retirement_authorization execution_authorized admission_authorized authorized
approved evidence_digest policy_digest source_commit source_tree plan_digest
passed failed skipped deferred errors duration_seconds duration_ms lane case_id exit_code
historical_reservation_id historical_sequence historical_event r03_receipt_digest r03_disposition
r04_transaction_id r04_state r04_terminal_digest reason_code qualification_run_id workstream
case_count receipt_count_expected actual_execution standard_completed enhanced_excluded
enhanced_executed standard_case_count enhanced_excluded_count enhanced_executed_count
wall_seconds cpu_seconds peak_rss_bytes status_median_seconds warm_median_seconds
unauthorized_effects fixture_preserved workload scale reported_rows result bytes inodes
allocated_bytes apparent_bytes incremental_bytes unique_inodes
""".split()
LISTS = ("failure_reasons", "reason_codes", "reasons", "reference_ids", "holds", "missing_evidence",
         "supported_actions", "advisory_eligible_actions", "admission_reasons",
         "receipt_ids", "operation_ids", "scope_notes")
LABELS = {"released_bytes": "Released allowance", "released_inodes": "Released inode allowance",
          "supported_actions": "Supported only", "advisory_eligible_actions": "Advisory only",
          "execution_authorization": "Execution authorized", "plan_id": "Exact plan ID",
          "producer_owner": "Owner"}


def label(key):
    return LABELS.get(key, key.replace("_", " ").capitalize())


def fields(view, row, keys=FIELDS, *, missing=False):
    for key in keys:
        if key in row or missing:
            value = row.get(key)
            if not isinstance(value, (list, dict)):
                view.field(label(key), size(value) if key.endswith("_bytes") else value)


def lists(view, row):
    for key in LISTS:
        values = row.get(key)
        if isinstance(values, list):
            for item in values[:12]:
                view.field(label(key), item)
            if len(values) > 12:
                view.line(f"  {len(values)-12} more entries in machine output")
            if not values:
                view.field(label(key), "None reported")


def capacity(view, data, policy):
    view.heading("Storage capacity")
    for key, title in (("guest", "Guest"), ("physical_host", "Physical host"),
                       ("source", "Source"), ("destination", "Destination"), ("nas", "NAS")):
        entry = data.get(key) or {}
        band = safe(entry.get("pressure"))
        floor = entry.get("inode_free_percent_floor")
        percent = f"{floor}%" if type(floor) is int else "Unknown"
        view.field(title + " free", f"{size(entry.get('free_bytes'))} | {band}", role(band))
        if entry:
            view.field("  Inode free floor", f"{percent} | {safe(entry.get('inode_pressure'))}")
            fields(view, entry, ["capability", "inode_free", "inode_total", "measurement_status"])
    fields(view, policy, ["managed_bytes", "routine_reserve_bytes", "guest_reserve_bytes",
                          "host_preferred_bytes", "host_emergency_bytes", "nas_reserve_bytes",
                          "inode_min_free_percent", "low_percent", "high_percent"])


def overview(view, result):
    cached = "latest" in result
    row = (result.get("latest") or {}) if cached else result
    ctx = view.context
    config = ctx.get("config", {})
    reservation = result.get("producer_reservation") or {}
    account = row.get("accounting") or {}
    current = not cached and row.get("freshness") == "current"
    view.field("Configured mode", config.get("mode"))
    view.field("Observation mode", row.get("mode"))
    if row.get("trigger") == "preview":
        view.line("  Read-only preview. No operation authorized.", "info")
    view.field("Workspace", row.get("workspace", ctx.get("workspace")))
    view.field("Source commit", (row.get("source") or {}).get("head"))
    fields(view, row, ["run_id", "trigger", "observed_at"])
    age = None
    try:
        stamp = datetime.fromisoformat(row["observed_at"].replace("Z", "+00:00"))
        seconds = (datetime.now(timezone.utc) - stamp).total_seconds()
        if seconds >= 0:
            age = f"{int(seconds)} s"
    except (AttributeError, TypeError, KeyError, ValueError, OverflowError):
        pass
    view.field("Observation age", age)
    if cached:
        view.line("  Cached snapshot only. Capacity reflects the observation time.", "warn")
        view.field("Last result", row.get("status"))
    view.field("Freshness", row.get("freshness"))
    capacity(view, row.get("capacity") or {}, ctx.get("budgets", {}))
    view.heading("Managed accounting")
    complete = current and account.get("complete") is True and account.get("coverage") == "complete"
    view.field("Current verified total", size(row.get("managed_allocated_bytes") if complete else None))
    view.field("Verified lower bound", size(row.get("managed_observed_bytes") if current else None))
    view.field("Managed pressure", row.get("managed_pressure") if current else None)
    fields(view, account, ["coverage", "pending_reconciliation", "unresolved_records"], missing=True)
    fields(view, account, ["measured_records", "verified_records", "allocation_identities",
                           "rows_inserted", "rows_retired", "rows_updated", "proof_members_checked",
                           "shared_proofs_reused", "proof_records_deferred"])
    for name, state in islice((account.get("namespace_states") or {}).items(), 24):
        view.field("  " + safe(name), state)
    view.heading("Framework health")
    view.field("R01 Accounting", account.get("coverage"))
    view.field("R02 Peak admission", "Not loaded | p5:r02:status")
    view.field("R03 Reservation", reservation.get("state", "Not loaded | p5:r03:status"))
    fields(view, reservation, ["reservation_id", "producer_id", "peak_bytes", "peak_inodes",
                               "released_bytes", "released_inodes", "retained_digest"])
    coord = reservation.get("coordination") or {}
    view.field("R04 Coordination", coord.get("status", "Not loaded | p5:r04:status"))
    fields(view, coord, ["state", "transaction_id"])
    view.field("R05 Schedule configured", result.get("schedule_enabled", config.get("schedule_enabled")))
    view.field("Producer admission", "Unknown | requires producer preflight")
    if cached:
        view.field("Last scheduled snapshot", ctx.get("last_scheduled_at"))
    view.heading("Execution safety")
    view.field("Paused", config.get("paused"))
    view.field("Automation configured", config.get("automation_enabled"))
    fields(view, row, ["qualification_granted", "operational_trust"])
    if row.get("counts"):
        for key, count in islice(row["counts"].items(), 12):
            view.field("Decisions / " + safe(key), count)
    if row.get("effects") == []:
        view.field("Recorded effects", "None")
    view.field("Physical reclamation", "Not established")
    if not complete:
        view.line("! Current managed usage is unknown. Observation alone cannot establish readiness.", "warn")
    if row is not result:
        lists(view, row)
    return row, account.get("reason") or result.get("accounting_storage_reason")


def schedule(view, result):
    view.heading("Observe scheduling")
    fields(view, result, ["scheduler_available", "configured", "timer_enabled", "timer_active"], missing=True)
    timing = view.context.get("timing", {})
    view.field("Last timer trigger", timing.get("LastTriggerUSec"))
    view.field("Next timer trigger", timing.get("NextElapseUSecRealtime"))
    view.field("Service state", timing.get("ActiveState"))
    view.field("Last service start", timing.get("ExecMainStartTimestamp"))
    view.field("Service result", timing.get("Result") if timing.get("ExecMainStartTimestamp") else None)
    view.field("Mode", "Observe only")
    view.line("  Missing timing is unknown. Service exit does not prove accounting coverage.")


def summary(view, row):
    fields(view, row)
    if "historical_reservation_id" in row:
        view.line("  Historical evidence is retained separately. Rollover cannot establish completion.", "warn")
    for name in ("result", "measurements", "authority", "high_water", "coverage", "stage_demand", "proposal", "evidence", "receipt", "summary",
                 "counts", "coordination", "retained_allocation", "destination", "details",
                 "profile", "admission", "measurement", "recovery"):
        part = row.get(name)
        if isinstance(part, dict):
            view.heading("Sampled high water | advisory" if name == "high_water" else label(name))
            fields(view, part)
            lists(view, part)
            for key in ("counts", "authority"):
                if isinstance(part.get(key), dict):
                    fields(view, part[key])
        elif name == "coverage" and part:
            view.field("Coverage", part)
    if isinstance(row.get("gates"), dict):
        view.heading("Reported benchmark gates")
        for name, value in islice(row["gates"].items(), 12):
            view.field(label(safe(name)), value)
    proposal = row.get("proposal")
    allowance = row.get("released_allowance") or (proposal.get("released_allowance") if isinstance(proposal, dict) else None)
    if isinstance(allowance, dict):
        view.field("Released allowance", size(allowance.get("bytes")))
        view.field("Released inode allowance", allowance.get("inodes"))
    if "reservation_id" in row or allowance:
        view.field("Physical reclamation", "Not established")
    if row.get("stage_demand") or "sequence" in row:
        view.line("  R02 samples are advisory. Full-peak fallback retains the entire peak requirement.")
        view.field("Historical reservation ID", row.get("historical_reservation_id"))
        if row.get("historical_reservation_id") is None:
            view.line("  Historical lineage requires the separate rollover record.")
    if "retained_incomplete" in str(row.get("status")) or row.get("state") == "retained_incomplete":
        view.line("! Historical evidence retained. Successful completion is unproven.", "warn")


def records(row):
    if isinstance(row.get("artifact"), dict):
        return [row["artifact"]]
    for key in ("candidates", "records", "decisions", "lanes", "cases"):
        if isinstance(row.get(key), list):
            return row[key]
    return (row.get("decision") or {}).get("decisions")


def columns(row):
    return (row.get("producer_id") or row.get("producer"), row.get("artifact_class") or row.get("artifact_type"),
            row.get("disposition") or row.get("protection") or row.get("outcome") or row.get("status"))


def allocation(row):
    measured = row.get("measurement") or {}
    if measured.get("measurement_status") == "current":
        return size(measured.get("allocated_bytes"))
    return "Unknown"


def table(view, rows, offset):
    view.heading(f"Review | {len(rows)} returned")
    if not rows:
        view.line("  No matching rows on this page.")
        return
    view.line("  #   Producer / class       Disposition | allocation")
    for index, row in enumerate(rows[offset:offset+PAGE], 1):
        owner, kind, state = columns(row)
        name = safe(owner) + " / " + safe(kind)
        if "case_id" in row:
            name = safe(row["case_id"])
        if "operation_id" in row and not owner:
            name = "Operation receipt"
        short = name if len(name) <= 29 else name[:26] + "..."
        view.line(f"  {index:02}  {short:<29}  {safe(state)} | {allocation(row)}", role(state))
        identity = row.get("artifact_id") or row.get("operation_id") or row.get("case_id")
        if identity:
            view.field("  ID", identity, "secondary")
        if "retention" in row:
            view.field("  Review due", (row.get("retention") or {}).get("review_due"))
            view.field("  Advisory action", row.get("advisory_action"))
        if row.get("plan_id"):
            view.field("  Plan", row["plan_id"], "secondary")
        if row.get("reason_codes"):
            view.field("  Reason", row["reason_codes"][0])
    view.line(f"  Rows {offset+1}-{min(len(rows), offset+PAGE)} of {len(rows)}. Review grants no authority.")


def detail(view, row, result):
    view.heading("Selected record")
    summary(view, row)
    lists(view, row)
    if "artifact_id" in row:
        view.field("Allocation", allocation(row))
        view.field("Retention review due", (row.get("retention") or {}).get("review_due"))
        if row.get("disposition") in {"review_eligible", "exact_review_required", "pending_approval"}:
            view.line("  Review only. No effect has been approved here.", "warn")
        if row.get("disposition") == "deferred_enhanced":
            view.line("  Enhanced qualification is deferred. Preserve this artifact.", "warn")
        for key in ("reference_ids", "holds", "supported_actions"):
            if key not in row and key not in result:
                view.field(label(key), "Unavailable")
        if "artifact" in result:
            lists(view, result)
            fields(view, result, ["operation_supported", "approval_required_for_mutation", "execution_authorization"])
        view.line("  Supported actions still require independent authority. Check holds and references.")


def projection(value, depth=0):
    """Only approved fields are displayable. No raw paths, signatures or arbitrary maps."""
    if depth >= 5:
        return "[depth limit]"
    if isinstance(value, dict):
        allowed = FIELDS + list(LISTS) + [
            "coverage", "stage_demand", "retention", "profile", "measurement", "artifact",
            "allocated_bytes", "apparent_bytes", "observation_id", "decision_digest", "next_cursor",
            "proposal", "reason", "budget_bytes", "complete", "historical_reservation_id"]
        return {k: projection(value[k], depth+1) for k in dict.fromkeys(allowed) if k in value}
    if isinstance(value, list):
        return [projection(v, depth+1) for v in value[:12]]
    return safe(value) if isinstance(value, str) else value


def answer(prompt):
    try:
        return input(prompt).strip()[:160]
    except EOFError:
        return "q"


def review(view, result, *, explain=None, more=None):
    prior = deque(maxlen=4)
    offset, match, selected = 0, "", None
    while True:
        rows = records(result) or []
        if match:
            rows = [r for r in rows if match in " ".join(map(safe, columns(r))).casefold()]
        table(view, rows, offset)
        if "next_cursor" in result:
            view.field("Next cursor", result["next_cursor"])
        if not view.interactive:
            if len(rows) > PAGE:
                view.line("  Use --interactive or --format json for remaining rows.")
            return
        key = answer("[1-8] Detail  [F] Filter  [N/P] Page  [J] JSON  [B] Back  [Q] Quit > ").lower()
        if key in {"b", "q"}:
            return
        if key == "f":
            match = answer("Producer, class or disposition (blank clears) > ").casefold()
            offset, selected = 0, None
        elif key == "n" and offset+PAGE < len(rows):
            offset += PAGE
            selected = None
        elif key == "n" and more and result.get("next_cursor"):
            page = more(result["next_cursor"])
            prior.append((result, offset))
            result = page
            offset, selected = 0, None
        elif key == "p":
            if offset == 0 and prior:
                result, offset = prior.pop()
                match = ""
            else:
                offset = max(0, offset-PAGE)
            selected = None
        elif key in tuple("12345678") and offset+int(key) <= len(rows):
            row = rows[offset+int(key)-1]
            info = explain(row["artifact_id"]) if explain else result
            selected = info if "artifact" in info else row
            detail(view, info.get("artifact", row), info)
        elif key == "j":
            data = selected if selected is not None else rows[offset:offset+PAGE]
            view.heading("Display JSON | limited fields")
            encoded = json.dumps(projection(data), indent=2, sort_keys=True, ensure_ascii=True)
            if len(encoded) <= 16384:
                for line in encoded.splitlines():
                    view.line(line)
            else:
                view.line("  Page too large. Select one record first.")
        else:
            view.line("  Choose an available row or page.", "warn")


def render(view, title, result, *, explain=None, more=None):
    view.heading("Pocket Lab Lite | Development Storage")
    view.line("  " + title, "info")
    row, reason = result, None
    if "latest" in result or "accounting" in result:
        row, reason = overview(view, result)
    elif "scheduler_available" in result:
        schedule(view, result)
    elif result.get("status") in {"paused", "resumed"}:
        view.field("Previously paused", view.context.get("paused"))
        view.field("Paused now", result["status"] == "paused")
        view.field("Configured mode", view.context.get("config", {}).get("mode"))
        view.line("  The pause gate affects maintenance. Resuming grants no execution authority.")
    else:
        summary(view, result)
        budget = (result.get("decision") or result).get("budget")
        if budget:
            capacity(view, budget, {})
            managed = budget.get("managed") or {}
            view.field("Managed budget", size(managed.get("budget_bytes")))
            view.field("Budget pressure", managed.get("pressure"))
            view.line("  Policy observations are advisory. Review requires separate execution authority.")
        elif "physical_host" in result:
            capacity(view, result, {})
        if "plan_id" in result:
            view.line("  Keep the exact JSON plan for review. Display text cannot be used as approval.", "warn")
    if view.context.get("reservation") is not None:
        view.heading("Producer admission")
        admission = view.context["reservation"]
        fields(view, admission, ["status", "reservation_id", "peak_bytes", "peak_inodes",
                                 "admission_mode", "r04_transaction_id"])
        lists(view, admission)
        if view.context.get("demand"):
            view.heading("Publication demand")
            fields(view, view.context["demand"], ["stage", "admission_mode", "peak_bytes", "peak_inodes"])
            lists(view, view.context["demand"])
        fields(view, view.context, ["artifact_bytes", "drained", "settlement"], missing=True)
        view.field("Scratch cleanup", "Not reported")
        view.field("Physical reclamation", "Not established")
    if "execution_authorization" not in result or "accounting" in result or "latest" in result or (
            "scheduler_available" in result or result.get("status") in {"paused", "resumed"}):
        fields(view, result, ["execution_authorization"], missing=True)
    lists(view, result)
    if isinstance(result.get("artifact"), dict):
        detail(view, result["artifact"], result)
    codes = row.get("reason_codes") or result.get("reason_codes") or []
    if reason:
        view.field("Accounting reason", reason)
    state = result.get("status") or result.get("outcome") or result.get("state") or result.get("disposition") or "Review"
    if view.context.get("display_interrupted"):
        view.line("  Stage display interrupted during finalization. Review the terminal result.", "warn")
    if view.events:
        view.field("Elapsed", f"{time.monotonic()-view.started:.2f} s")
    if "latest" in result:
        view.field("Observation readiness", state)
    elif view.context.get("drained") is False:
        view.field("Child outcome", state)
    else:
        view.field("Result", state)
    if state == "deferred" and row.get("effects") == []:
        view.line("  Observation deferred. No lifecycle effects recorded.", "warn")
    if view.context.get("drained") is False:
        view.line("! Child drain unresolved. Inspect p5:r03:status. Settlement is unconfirmed.", "danger")
    if row.get("next_action"):
        view.field("Engine guidance", row["next_action"])
    blocker = next((code for code in [reason, *codes[:80]] if code in GUIDE), None)
    view.field("Next", GUIDE.get(blocker, "Review docs/development/developer-storage-lifecycle.md"), "info")
    if "reported_rows" in row:
        view.line("  Report preview shows at most eight records. Totals and statuses are supplied by the input.", "warn")
    if row.get("candidates") and view.context.get("decision_page"):
        decisions = {d["artifact_id"]: d for d in view.context["decision_page"]}
        # Exact identity join only. P5 disposition and plan always take priority.
        linked = []
        for candidate in row["candidates"]:
            evidence = decisions.get(candidate["artifact_id"], {})
            if evidence.get("producer_id") != candidate["producer_id"]:
                evidence = {}
            linked.append({**evidence, **candidate})
        row = {**row, "candidates": linked}
    if records(row) is not None and ("artifact" not in row or view.interactive):
        review(view, row, explain=explain, more=more)
