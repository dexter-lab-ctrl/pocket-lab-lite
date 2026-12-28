"""Bounded read-only review. Historical conditions never establish current capacity."""
from collections import Counter
from datetime import timedelta
import os
from itertools import islice
import time

import dev_storage_maintenance as maintenance
import dev_storage_observation as observation
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, read_bounded, relative_dir, require_private
from dev_storage_planning import now_utc
from dev_storage_receipts import exists, lock, record
import storage_observations as cache
from storage_terminal import safe, size

ERRORS = (ValueError, OSError, TypeError, KeyError, OverflowError, RuntimeError)


def samples(root, issues):
    _, _, digest = maintenance.policy_context()
    with maintenance.domain(root, shared=True) as (repo, fd, workspace):
        rows = {}
        try:
            with relative_dir(repo, cache.DIRECTORY) as directory:
                require_private(directory)
                if exists(directory, ".next-" + cache.SLOT):
                    issues.append("HISTORY_PUBLICATION_INCOMPLETE")
                rows = {r["run_id"]: dict(r, origin="convenience") for r in cache.read(directory, workspace)}
        except FileNotFoundError:
            issues.append("NO_CONVENIENCE_HISTORY")
        except ERRORS:
            issues.append("HISTORY_UNAVAILABLE")
        latest, code = maintenance.read_latest_detail(fd, workspace, digest)
        if code:
            issues.append(code)
        if latest and not code:
            summary = latest["summary"]
            if summary["mode"] == "observe" and summary["freshness"] == "current" and latest.get("allocation_ref"):
                key = summary["run_id"]
                previous = rows.get(key, {})
                row = cache.compact(summary, previous.get("elapsed_ms"), previous.get("cpu_ms"))
                if cache.valid(row, workspace):
                    if not previous:
                        issues.append("LATEST_ONLY_SAMPLE")
                    rows[key] = dict(row, origin="sqlite")
        return list(rows.values())


def window(rows, days, end):
    dates = [(end.date() - timedelta(days=i)).isoformat() for i in reversed(range(days))]
    rows = sorted((r for r in rows if dates[0] <= r["observed_at"][:10]
                   and p.instant(r["observed_at"]) <= end), key=lambda row: p.instant(row["observed_at"]))
    daily = {r["observed_at"][:10]: r for r in rows}
    missing = [date for date in dates if date not in daily]
    deltas = {}
    for key in ("source_bytes", "guest_bytes", "physical_bytes", "managed_bytes"):
        values = [r for r in rows if r[key] is not None]
        binding = {(r["workspace"], r["platform"], r["policy_digest"], r["config_digest"],
                    r["source"]["head"], r["source"]["tree"]) for r in rows}
        comparable = (len(values) >= 2 and len(binding) == 1
                      and p.instant(values[-1]["observed_at"]) > p.instant(values[0]["observed_at"]))
        deltas[key] = ({"change_bytes": values[-1][key] - values[0][key],
                        "first_run": values[0]["run_id"], "last_run": values[-1]["run_id"]}
                       if comparable else None)
    scheduled = Counter(r["status"] for r in rows if r["trigger"] == "scheduled")
    return dict(days=days, dates=dates, missing_days=missing, observations=rows, count=len(rows),
                first=rows[0]["observed_at"] if rows else None, last=rows[-1]["observed_at"] if rows else None,
                deltas=deltas, scheduled_publications=dict(scheduled),
                measured_runs=sum(r["elapsed_ms"] is not None for r in rows),
                elapsed_ms=sum(r["elapsed_ms"] or 0 for r in rows) if any(r["elapsed_ms"] is not None for r in rows) else None,
                cpu_ms=sum(r["cpu_ms"] or 0 for r in rows) if any(r["cpu_ms"] is not None for r in rows) else None)


def operations(root, within, issues):
    page = maintenance.Manager(root).history(limit=40)
    if page["next_cursor"]:
        issues.append("P3_MORE_PAGES")
    rows = []
    for item in page["records"]:
        if not item.get("recorded_at"):
            issues.append("P3_UNDATED_EVIDENCE")
        elif within(item["recorded_at"]):
            rows.append({key: item[key] for key in ("operation_id", "outcome", "verification", "recorded_at")})
    return {"outcomes": dict(Counter(r["outcome"] for r in rows)), "records": rows,
            "verified_completions": sum(r["outcome"] == "completed" and r["verification"] == "verified" for r in rows),
            "interrupted": sum(r["outcome"] == "interrupted" for r in rows),
            "next_cursor": page["next_cursor"]}


def slot(root, within, issues):
    import dev_storage_reservation as reservations
    with reservations.gate(root, shared=True) as (fd, workspace):
        current = reservations.current(fd, workspace)
        if not current:
            return {"state": "none"}
        result = {key: current[key] for key in ("state", "producer_id", "reservation_id", "created_at")}
        if current["state"] == "retained_incomplete":
            from dev_storage_p5_retained_incomplete import verify_recorded_retained
            receipt = verify_recorded_retained(root, current, fd=fd, workspace=workspace)
        elif current["state"] == "abandoned":
            from dev_storage_p5_abandonment import verify_recorded_abandonment
            receipt = verify_recorded_abandonment(fd, current)
        else:
            return result  # creation time cannot date terminal settlement
        allocation = receipt.get("retained_allocation") or {}
        return dict(result, recorded_at=receipt["recorded_at"], in_window=within(receipt["recorded_at"]),
                    released_allowance_bytes=receipt["released_bytes"],
                    retained_allocated_bytes=allocation.get("allocated_bytes"),
                    retained_logical_bytes=allocation.get("apparent_bytes"))


def measurements(root, within, issues):
    import dev_storage_r02_measurement as r02
    from dev_storage_authority import workspace_identity
    from dev_storage_reservation import canonical_producer
    found = {}

    def add(row, origin):
        if row["workspace"] != workspace or row["producer_id"] != canonical_producer(row["producer"]):
            raise ValueError("Measurement binding")
        if within(row["updated_at"]):
            high = row.get("high_water") or {}
            found[row["reservation_id"]] = {
                **{k: row[k] for k in ("reservation_id", "producer_id", "updated_at", "source_head",
                                      "source_tree", "policy_digest", "event")},
                "origin": origin, "sample_count": row["coverage"]["sample_count"],
                "coverage": row["coverage"]["status"], "allocated_bytes": high.get("allocated_bytes"),
                "logical_bytes": high.get("apparent_bytes"), "unique_inodes": high.get("unique_inodes")}

    with absolute_dir(root) as repo:
        workspace = workspace_identity(root, repo)
        with relative_dir(repo, r02.DOMAIN) as domain, lock(domain, shared=True):
            require_private(domain)
            r02._require_only_slot(domain)
            if exists(domain, r02.PENDING):
                issues.append("R02_ROLLOVER_PENDING")
            if exists(domain, r02.HISTORY):
                with relative_dir(domain, r02.HISTORY, private=True) as history:
                    with os.scandir(history) as entries:
                        names = sorted(entry.name for entry in islice(entries, 2 * r02.MAX_HISTORY)
                                       if entry.name.endswith(r02.ROLLOVER_SUFFIX))
                    if len(names) > 8:
                        issues.append("R02_HISTORY_PAGE_LIMIT")
                    for name in names[:8]:
                        observation.tick()
                        token = name.removesuffix(r02.ROLLOVER_SUFFIX)
                        try:
                            proof = record(history, name, "p5-r02-measurement-rollover", limit=r02.MAX_RECORD)
                            raw = read_bounded(history, token + ".json", r02.MAX_RECORD)
                            old = p.decode(raw)
                            p.validate_schema("p5-r02-measurement", old)
                            if (token != old["reservation_id"] or token != proof["historical_reservation_id"]
                                    or r02._binding_view(old) != proof["historical_binding"]
                                    or p.digest(old) != proof["historical_measurement_digest"]
                                    or r02._raw_sha256(raw) != proof["historical_measurement_bytes_sha256"]):
                                raise ValueError("Rollover binding")
                            add(old, "rollover")
                        except ERRORS:
                            issues.append("R02_HISTORY_INVALID")
            if exists(domain, r02.SLOT):
                add(record(domain, r02.SLOT, "p5-r02-measurement", limit=r02.MAX_RECORD), "latest")
    return sorted(found.values(), key=lambda r: p.instant(r["updated_at"]))


def settlements(root, within, issues):
    """Only terminal R04 claims scoped to this workspace. Never call reconcile."""
    import dev_storage_r04_coordination as r04
    if not r04.is_enrolled(root):
        issues.append("P5_R04_WORKSPACE_NOT_ENROLLED")
        return None
    marker = r04.validate_enrollment(root)
    rows = {}

    def add(value):
        if value["workspace"] != marker["workspace"] or value["producer"] == "p3-lifecycle":
            return
        r04._check_slot(value, marker)
        if value["state"] in r04.TERMINAL_STATES and value.get("terminal_digest") and within(value["updated_at"]):
            rows[value["transaction_id"]] = {k: value[k] for k in (
                "transaction_id", "producer_id", "local_reservation_id", "updated_at", "state")}

    with r04._open_state(r04._state_path(), create=False) as fd:
        if fd is None:
            raise ValueError("Coordinator unavailable")
        with lock(fd, shared=True):
            r04._validate_domain(r04._scan_domain(fd), fd, expected=marker)
            with relative_dir(fd, r04.HISTORY, private=True) as history:
                if exists(history, r04.HISTORY_COMPACTION):
                    issues.append("R04_COMPACTED_HISTORY_EXCLUDED")
                for name in r04._history_record_names(history):
                    observation.tick()
                    add(record(history, name, "p5-r04-coordination"))
            value = r04._slot(fd)
            if value:
                add(value)
    return {"records": list(rows.values()), "outcomes": dict(Counter(r["state"] for r in rows.values()))}


def report(root, days):
    end = p.instant(now_utc())
    issues = []
    with observation.budget(time.monotonic() + 12):
        try:
            rows = samples(root, issues)
        except ERRORS:
            issues.append("OBSERVATIONS_UNAVAILABLE")
            rows = []
        result = window(rows, days, end)

        def within(value):
            return result["dates"][0] <= p.utc(value)[:10] and p.instant(value) <= end

        for key, read in (("slot", slot), ("measurements", measurements),
                          ("operations", operations), ("settlements", settlements)):
            try:
                observation.tick()
                result[key] = read(root, within, issues)
            except ERRORS:
                issues.append(key.upper() + "_UNAVAILABLE")
                result[key] = None
    latest = result["observations"][-1] if result["count"] else {}
    actions = result.get("operations") or {}
    if (result.get("slot") or {}).get("state") == "active":
        advice = ("Review the active reservation before further work.", "p5:r03:status")
    elif actions.get("outcomes", {}).get("recovery_required") or "P3_UNDATED_EVIDENCE" in issues:
        advice = ("Review outstanding lifecycle evidence.", "history")
    elif latest.get("coverage") != "complete" or latest.get("unresolved"):
        advice = ("Review missing or unresolved allocation scopes.", "maintenance:preview")
    elif not result["deltas"]["managed_bytes"]:
        advice = ("Insufficient comparable history. Review the latest observation.", "maintenance:status")
    elif issues or result["missing_days"]:
        advice = ("Coverage is partial. Review current evidence.", "doctor")
    else:
        advice = ("Use producer preflight before planning a large operation.", "help -- --search preflight")
    result.update(issues=sorted(set(issues)), status="unknown" if not result["count"] else
                  "partial" if issues or result["missing_days"] or not result["deltas"]["managed_bytes"]
                  or latest.get("coverage") != "complete" else "complete",
                  recommendation=advice[0], next_command="task lite:dev:storage:" + advice[1],
                  through=p.utc(end.isoformat()), execution_authorization=False)
    return result

def counts(value):
    if value is None:
        return "Unknown"
    return ", ".join(f"{key} {n}" for key, n in sorted(value.items())) or "None recorded"


def render(view, data):
    view.heading(f'Pocket Lab Lite | {data["days"]}-day storage insights')
    view.field("UTC window", data["dates"][0] + " through " + data["through"])
    view.field("Published observations", data["count"])
    view.field("First", data["first"])
    view.field("Last", data["last"])
    view.field("Missing days", ", ".join(data["missing_days"]) or "None")
    view.heading("Last observation per day | GiB")
    daily = {row["observed_at"][:10]: row for row in data["observations"]}
    metrics = ("source_bytes", "guest_bytes", "physical_bytes", "managed_bytes")
    view.line("Date       | Workspace | Guest | Physical | Managed", "info")
    for date in data["dates"]:
        row = daily.get(date, {})
        values = ["?" if row.get(key) is None else f"{row[key]/1024**3:.2f}" for key in metrics]
        view.line(date + " | " + " | ".join(values))
    view.heading("First to last comparable sample")
    for key, delta in data["deltas"].items():
        change = delta["change_bytes"] if delta else None
        view.field(key.removesuffix("_bytes"), "Insufficient comparable history" if change is None
                   else ("-" if change < 0 else "+") + size(abs(change)))
    view.line("Free-space changes cannot establish savings. ? means unknown or inapplicable.")
    if daily:
        row = data["observations"][-1]
        view.heading("Last recorded accounting | historical")
        view.field("Run", row["run_id"])
        view.field("Coverage", row["coverage"])
        view.field("Protected candidates", row["protected"])
        view.field("Protected lower bound", size(row["protected_lower_bound"]))
        view.field("Unresolved scopes", ", ".join(row["unresolved"]) or
                   ("None" if row["coverage"] == "complete" else "Coverage incomplete"))
    view.heading("Producer activity | bounded evidence")
    for sample in data["measurements"] or []:
        view.field(safe(sample["producer_id"]), f'{sample["coverage"]} | {sample["sample_count"]} samples')
        view.field("Sampled allocated peak", size(sample["allocated_bytes"]))
        view.field("Sampled logical peak", size(sample["logical_bytes"]))
    if not data["measurements"]:
        view.field("Sampled peaks", "Unavailable" if data["measurements"] is None else "None recorded")
    view.line("Transition samples only. Initial admission uses the full planning peak.")
    operations = data["operations"] or {}
    view.field("P3 page outcomes", counts(operations.get("outcomes")))
    view.field("Verified completions", operations.get("verified_completions"))
    view.field("Interrupted", operations.get("interrupted"))
    view.field("R04 settlements", counts((data["settlements"] or {}).get("outcomes")))
    current = data["slot"] or {}
    view.field("Current local slot", current.get("state"))
    if current.get("state") == "retained_incomplete":
        view.line("Protected incomplete output remains. Released allowance is not physical reclamation.", "warn")
    if "recorded_at" in current:
        view.field("Settlement timestamp", current["recorded_at"])
        view.field("Released allowance", size(current["released_allowance_bytes"]))
        view.field("Retained allocation", size(current["retained_allocated_bytes"]))
        view.field("Retained logical size", size(current["retained_logical_bytes"]))
    view.heading("Observe | published runs only")
    view.field("Scheduled outcomes", counts(data["scheduled_publications"]))
    view.field("Timed observations", data["measured_runs"])
    view.field("Elapsed ms", data["elapsed_ms"])
    view.field("Process CPU ms", data["cpu_ms"])
    view.field("Report coverage", data["status"])
    for issue in data["issues"]:
        view.line("! " + safe(issue), "warn")
    view.line(data["recommendation"])
    view.line(data["next_command"], "info")
