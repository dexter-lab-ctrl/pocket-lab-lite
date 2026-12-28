"""Local read-only development storage projections. No operation dispatch."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import sys
import time
from types import SimpleNamespace

import dev_storage_policy as policy
from dev_storage_planning import now_utc
from dev_storage_receipts import reason
import storage_terminal as ui

PREFIX = "task lite:dev:storage:"
ROUTES = {"source-package": "p4:source:managed", "browser": "p4:browser:managed",
          "cache-generation": "p4:cache:regenerate", "qualification-controller": None}
RECOVERY = "p5:r03:status"
COORDINATION = "p5:r04:status"
PREVIEW = "maintenance:preview"
SCHEDULE = "maintenance:schedule:status"
PRIORITY = ("recovery_required", "blocked", "unknown", "warning", "deferred", "healthy", "disabled")
ERRORS = (OSError, ValueError, TypeError, KeyError, RuntimeError, ImportError, OverflowError)


def producers():
    from dev_storage_reservation import canonical_producer
    return {canonical_producer(alias): alias for alias in ROUTES}


def finding(items, group, scope, state, code, explanation, task=None, *, at=None):
    if not isinstance(code, str) or not re.fullmatch("[A-Z][A-Z0-9_]{0,159}", code):
        code = "EVIDENCE_UNAVAILABLE"
    items.append(dict(group=group, scope=scope, state=state, code=ui.safe(code),
                      explanation=ui.safe(explanation), at=at or now_utc(),
                      next_command=PREFIX + task if task else None))


def disposition(items):
    ordered = sorted(items, key=lambda item: PRIORITY.index(item["state"]))
    first = next((item for item in ordered if item["state"] != "disabled"), None)
    next_step = next((x for x in ordered if x["next_command"] and
                      x["state"] not in {"disabled", "healthy"}), None)
    return {"findings": items, "status": first["state"] if first else "unknown",
            "next_command": next_step["next_command"] if next_step else None,
            "execution_authorization": False}


def capacity_rows(root, items):
    import dev_storage_maintenance as maintenance
    group = "Capacity and policy"
    at = now_utc()
    settings, _, _ = maintenance.policy_context()
    raw = maintenance.capacity.workspace_observation(root, at)
    destination = os.environ.get("POCKETLAB_DEV_ARCHIVE_ROOT")
    if destination:
        try:
            with maintenance.absolute_dir(Path(destination)) as fd:
                raw["destination"] = maintenance.capacity.observation(fd, at, "destination-filesystem")
        except ERRORS:
            raw["destination"] = None
    dimensions = maintenance.safe_capacity(raw, settings, at)
    for name in ("source", "guest", "physical_host", "destination", "nas"):
        dim = dimensions[name]
        if name == "destination" and not destination:
            finding(items, group, name, "disabled", "DESTINATION_UNSET",
                    "No archive destination configured.", at=at)
            continue
        for key, label, value in (
            ("pressure", "free", ui.size(dim["free_bytes"])),
            ("inode_pressure", "inodes", str(dim["inode_free_percent_floor"]) + "% free"
             if dim["inode_free_percent_floor"] is not None else "Unknown"),
        ):
            band = dim[key]
            if key == "inode_pressure" and (name in {"physical_host", "nas"} or band == "not_applicable"):
                continue
            state = {"normal": "healthy", "high": "warning", "critical": "blocked",
                     "watch": "warning", "warning": "warning", "not_applicable": "disabled",
                     "disabled": "disabled"}.get(band, "unknown")
            finding(items, group, name.replace("_", " ") + " " + label, state,
                    f"{name}_{label}_{band}".upper(), f"{band} | {value}", PREVIEW, at=at)


def accounting_rows(root, items):
    from dev_storage_maintenance import dispatch
    result = dispatch(root, SimpleNamespace(command="status"))
    summary = result["latest"] or {}
    accounting = summary.get("accounting") or {}
    coverage = accounting.get("coverage", "unknown")
    freshness = summary.get("freshness", "unknown")
    pressure = summary.get("managed_pressure", "unknown")
    state = ("unknown" if not accounting else "healthy" if accounting.get("complete") is True
             and freshness == "current" and pressure in {"low", "between"} else "warning")
    code = result.get("accounting_storage_reason") or accounting.get("reason") or "ACCOUNTING_" + coverage.upper()
    finding(items, "Capacity and policy", "Managed accounting", state, code,
            f"Coverage {coverage} | {freshness} | pressure {pressure}. Cached totals cannot grant admission.",
            PREVIEW, at=summary.get("observed_at"))
    slot = result["producer_reservation"]
    active = slot["state"] == "active"
    finding(items, "Producer readiness", "Local reservation", "blocked" if active else "healthy",
            "P5_RESERVATION_UNRESOLVED" if active else "RESERVATION_CLEAR",
            "Active allowance " + ui.size(slot["peak_bytes"]) if active else "Slot state " + slot["state"], RECOVERY)
    if result["status"] == "paused":
        finding(items, "Maintenance", "Observe", "deferred", "P5_PAUSED",
                ui.GUIDE["P5_PAUSED"], "maintenance:status")


def scheduler_rows(root, items):
    import dev_storage_maintenance as maintenance
    from dev_storage_schedule import schedule, systemctl
    from dev_storage_observation import remaining
    from storage_console import schedule_details
    _, _, digest = maintenance.policy_context()
    with maintenance.domain(root, shared=True) as (_, fd, workspace):
        enabled = maintenance.read_config(fd, workspace, digest)["schedule_enabled"]
    context = SimpleNamespace(context={"workspace": workspace})

    def query(*args):
        return systemctl(*args, timeout=remaining(2))

    timer = schedule(root, workspace, "status", enabled=enabled, persist_enabled=None, command=query)
    state = ("unknown" if not timer["scheduler_available"] else
             "healthy" if timer["configured"] and timer["timer_active"] and timer["timer_enabled"] else
             "disabled" if not any(timer[k] for k in ("configured", "timer_active", "timer_enabled")) else "warning")
    finding(items, "Maintenance", "Observe timer", state,
            next(iter(timer["reason_codes"]), "TIMER_" + state.upper()),
            " | ".join(f"{k} {ui.safe(timer[k])}" for k in ("configured", "timer_enabled", "timer_active")), SCHEDULE)
    if timer["scheduler_available"]:
        schedule_details(context, root, command=query)
        timing = context.context.get("timing", {})
        started = timing.get("ExecMainStartTimestamp")
        result = timing.get("Result") if started else None
        if result or timer["configured"]:
            finding(items, "Maintenance", "Last service result",
                    "healthy" if result == "success" else "warning" if result else "unknown",
                    "SERVICE_RESULT" if result else "SERVICE_RESULT_MISSING",
                    f"{ui.safe(started)} | {ui.safe(result)}", SCHEDULE)


def coordination(root, items):
    import dev_storage_r04_coordination as r04
    row = r04.status(root)
    busy = row["state"] not in {"none", *r04.TERMINAL_STATES}
    if row["status"] == "unenrolled":
        state, explanation = "deferred", "Local serialization only. No shared enrollment."
    elif row["status"] != "ready":
        state, explanation = "unknown", "Shared coordination cannot be verified."
    elif busy:
        state, explanation = "blocked", ui.GUIDE["P5_R04_SHARED_SLOT_BUSY"]
    else:
        state, explanation = "healthy", "Shared slot state " + row["state"]
    code = "P5_R04_SHARED_SLOT_BUSY" if state == "blocked" else row["reason_codes"][0]
    finding(items, "Producer readiness", "Workspace coordination", state, code, explanation, COORDINATION)


def recovery(root, items):
    from dev_storage_p5_recovery import inspect
    row = inspect(root)
    state = {"active": "blocked", "completed": "healthy", "none": "healthy",
             "retained_incomplete": "warning", "abandoned": "warning"}.get(row["status"], "recovery_required")
    finding(items, "Producer readiness", "R03 recovery", state, row["reason_codes"][0],
            f'{row["status"]} | {row["next_action"]}', RECOVERY)


def lifecycle(root, items):
    from dev_storage_reservation import fence_p3
    fence_p3(root)
    finding(items, "Producer readiness", "Lifecycle fence", "healthy", "P3_FENCE_CLEAR",
            "No unresolved lifecycle operation reported.")


def peak(root, items):
    from dev_storage_r02_measurement import status
    row = status(root)
    coverage = (row.get("coverage") or {}).get("status", "unknown")
    finding(items, "Producer readiness", "R02 transition samples",
            "deferred" if row["state"] == "none" else "unknown" if row["state"] == "refused"
            else "healthy" if coverage == "complete" else "warning", "FULL_PEAK",
            f'{row["state"]} | {coverage}. Initial admission always uses full peak. Samples are not maxima.',
            "p5:r02:status", at=row.get("updated_at"))


def syft(root, items, *, required=False):
    from security_assurance_toolchain import _candidate
    available = _candidate("syft") is not None
    finding(items, "Producer readiness", "Source package tool", "healthy" if available else "blocked" if required else "warning",
            "SYFT_CANDIDATE" if available else "P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE",
            "Syft candidate present. Integrity and version checked by producer." if available
            else ui.GUIDE["P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE"],
            "help -- --search source-packaging" if required else "preflight -- --producer source-packaging")


def doctor(root):
    from dev_storage_observation import budget, tick
    items = []
    with budget(time.monotonic() + 15):
        for probe, task in ((lifecycle, "history"), (coordination, COORDINATION), (recovery, RECOVERY),
                            (capacity_rows, PREVIEW), (accounting_rows, PREVIEW), (peak, "p5:r02:status"),
                            (syft, "preflight -- --producer source-packaging"), (scheduler_rows, SCHEDULE)):
            try:
                tick()
                probe(root, items)
            except ERRORS as exc:
                code = reason(exc)
                finding(items, "Evidence gaps", probe.__name__.replace("_", " "),
                        "recovery_required" if code == "P3_UNRESOLVED_OPERATION" else "unknown",
                        code, ui.GUIDE.get(code, "Evidence unavailable or outside the observation budget."), task)
    return disposition(items)


def paths_for(root, alias):
    from dev_storage_admission import approved_temporary_path, tool_paths
    if alias == "source-package":
        from dev_storage_package_producer import NAMESPACE
        return [root / NAMESPACE, approved_temporary_path(root, prepare=False)]
    if alias == "browser":
        from dev_storage_browser import NAMESPACE
        paths = [root / NAMESPACE, *tool_paths(npm=True)]
        temporary = os.getenv("POCKETLAB_DEV_TMPDIR")
        return paths + ([root / temporary] if temporary else [])
    if alias == "qualification-controller":
        # Only the controller's standard new run and nested evidence on this parent.
        return [root / ".pocketlab-dev/qualification-runs", *tool_paths(npm=True, pip=True)]
    if alias == "cache-generation":
        from dev_storage_cache_generation import NAMESPACE
        # tempfile.gettempdir() writes probe files. Accept only an existing
        # first-choice TMPDIR and never guess which fallback Python would use.
        temp = os.getenv("TMPDIR")
        if (not temp or not os.access(root / temp, os.W_OK | os.X_OK)
                or not (root / temp).is_dir()):
            raise policy.PolicyError("CACHE_TEMP_UNPROVEN")
        return [root / NAMESPACE, *tool_paths(pip=True), root / temp]
    raise policy.PolicyError("P5_PRODUCER_ID_UNSUPPORTED")


def preflight(root, producer):
    import dev_storage_profiles as profiles
    import dev_storage_reservation as slots
    from dev_storage_observation import budget
    alias = producers()[producer]
    peak_bytes, peak_inodes = slots.PEAKS[alias]
    items, boundaries = [], []
    command = ROUTES[alias]
    result = dict(producer=producer, profiles={kind: profiles.profile_for_class(producer, kind)
                  for kind in sorted(profiles.classes_for(producer))}, peak_bytes=peak_bytes,
                  peak_inodes=peak_inodes, admission_mode="full-peak", boundaries=boundaries,
                  reservation_created=False, producer_command=PREFIX + command if command else None)
    task = COORDINATION
    try:
        with budget(time.monotonic() + 15):
            coordination(root, items)
            task = RECOVERY
            recovery(root, items)
            task = "history"
            lifecycle(root, items)
            task = PREVIEW
            if os.environ.get("POCKETLAB_P5_PRODUCER_ADMISSION") not in (None, "required"):
                raise policy.PolicyError("P5_PRODUCER_ADMISSION_MODE_INVALID")
            if alias == "source-package":
                syft(root, items, required=True)
            paths = paths_for(root, alias)
            if any(not path.is_absolute() for path in paths) and Path.cwd() != root:
                raise policy.PolicyError("P5_PRODUCER_PATH_SCOPE_INVALID")
            slots.path_scope(paths)
            result["path_scopes"] = {
                "source-package": ["source", "package output", "private temporary"],
                "browser": ["source", "browser output", "npm"] + (["temporary"] if len(paths) > 2 else []),
                "cache-generation": ["source", "cache output", "pip", "temporary"],
                "qualification-controller": ["source", "default run and evidence", "npm", "pip"],
            }[alias]
            task = RECOVERY
            with slots.gate(root, shared=True) as (fd, workspace):
                active = slots.current(fd, workspace)
                result["reservation_state"] = active["state"] if active else "none"
                result["outstanding_bytes"] = active["peak_bytes"] if active and active["state"] == "active" else 0
                task = PREVIEW
                decision = slots.assess(root, alias, paths, active=active, details=boundaries)
            for code in decision["reason_codes"]:
                finding(items, "Admission", "Peak assessment", "blocked" if decision["status"] == "blocked"
                        else "warning", code, ui.GUIDE.get(code, "Review the producer boundary."),
                        RECOVERY if code == "P5_RESERVATION_UNRESOLVED" else PREVIEW)
            if decision["status"] == "proceed":
                finding(items, "Admission", "Full peak", "healthy", "FULL_PEAK",
                        "All observed filesystems and applicable backing volumes meet their reserves.")
    except ERRORS as exc:
        code = reason(exc)
        blocked = code.endswith("_INSUFFICIENT") or code in {
            "P3_UNRESOLVED_OPERATION", "P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE", "P5_RESERVATION_UNRESOLVED"}
        finding(items, "Admission", "Assessment", "blocked" if blocked else "unknown", code,
                ui.GUIDE.get(code, "A required path, reservation or capacity observation cannot be verified."), task)
    result.update(disposition(items))
    result["status"] = {"healthy": "proceed", "deferred": "proceed_with_warning", "warning": "proceed_with_warning",
                        "recovery_required": "blocked"}.get(result["status"], result["status"])
    return result


def render(view, report):
    command = report["command"]
    view.heading("Pocket Lab Lite | Storage " + command)
    view.line("Local Dev/Test | " + report["as_of"])
    if command == "preflight":
        view.field("Producer", report["producer"])
        for kind, profile in report["profiles"].items():
            view.field(kind, profile)
        view.field("Paths", ", ".join(report.get("path_scopes", [])) or None)
        view.field("Required peak", ui.size(report["peak_bytes"]))
        view.field("Required inodes", report["peak_inodes"])
        view.field("Local reservation", report.get("reservation_state"))
        view.field("Local outstanding allowance", ui.size(report.get("outstanding_bytes")))
        if report["producer"] == "developer-tool-cache":
            view.line("Cache execution also requires POCKETLAB_P4_TOOL_ID and POCKETLAB_P4_CACHE_INTENT.")
        if report["producer"] == "qualification-controller":
            view.line("Default new run and nested evidence only. Custom destinations need native review.")
        view.line("Full peak | R02 transition samples cannot reduce initial demand.")
        for index, row in enumerate(report["boundaries"], 1):
            view.heading(f'{index} | {row["boundary"]}')
            for key, value in row.items():
                if key != "boundary":
                    view.field(key.replace("_", " "), ui.size(value) if key.endswith("bytes") else value)
    groups = dict.fromkeys(item["group"] for item in report["findings"])
    order = {"Capacity and policy": 0, "Producer readiness": 1, "Admission": 2, "Maintenance": 3}
    for group in sorted(groups, key=lambda label: order.get(label, 4)):
        view.heading(group)
        for item in report["findings"]:
            if item["group"] == group:
                view.finding(item)
    view.heading("Advisory result")
    state = report["status"]
    view.field("Disposition", state.replace("_", " ").upper(),
               "ok" if state == "proceed" else ui.role(state))
    if report["next_command"]:
        view.line("Investigate | " + report["next_command"], "info")
    if state.startswith("proceed") and report.get("producer_command"):
        view.line("Explicit producer | " + report["producer_command"], "info")
    view.line("No authority granted. The producer must revalidate capacity and acquire its reservation.")


class Options(argparse.ArgumentParser):
    def error(self, message):
        # argparse normally echoes arbitrary untrusted input, including control sequences.
        self.exit(2, "Invalid storage arguments. See task lite:dev:storage:help.\n")


def main(argv=None):
    words = list(sys.argv[1:] if argv is None else argv)
    parser = Options(allow_abbrev=False)
    if not words:
        parser.error("")
    command = words.pop(0)
    if len(words) == 1 and words[0].startswith("--storage-task="):
        if len(words[0]) > 1024:
            parser.error("")
        try:
            words = shlex.split(words[0].split("=", 1)[1])
        except ValueError:
            parser.error("")
    if len(words) > 10 or any(len(w) > 160 or not w.isprintable() for w in words):
        parser.error("")
    if ui.protected() or os.getenv("POCKETLAB_QUALIFICATION_CONTEXT"):
        parser.error("")
    if command == "preflight":
        parser.add_argument("--producer", required=True, choices=sorted(producers()))
    elif command == "insights":
        parser.add_argument("--days", type=int, choices=range(1, 8), default=7)
    elif command == "help":
        parser.add_argument("--search", default="")
    elif command == "completion":
        parser.add_argument("--shell", required=True, choices=("bash", "zsh"))
    elif command != "doctor":
        parser.error("")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=ui.FORMATS)
    formats.add_argument("--json", dest="format", action="store_const", const="json")
    keys = [word.split("=", 1)[0] for word in words if word.startswith("--")]
    if len(set(keys)) != len(keys):
        parser.error("")
    args = parser.parse_args(words)
    if command == "help" and len(args.search) > 80:
        parser.error("")
    fmt = args.format or ("rich" if ui.terminal() else "json")
    if command == "completion" and args.format is None:
        fmt = "text"
    try:
        if command == "preflight":
            report = preflight(policy.ROOT, args.producer)
        elif command == "insights":
            import storage_insights
            report = storage_insights.report(policy.ROOT, args.days)
        elif command in {"help", "completion"}:
            import storage_catalog
            if command == "help":
                report = storage_catalog.catalog(policy.ROOT, args.search,
                                                 {name: ROUTES[alias] for name, alias in producers().items()})
            else:
                report = storage_catalog.completion(policy.ROOT, args.shell)
        else:
            report = doctor(policy.ROOT)
        report.update(command=command, as_of=now_utc(), schema_version="storage-productivity/v1",
                      execution_authorization=False)
        if fmt == "json":
            print(json.dumps(report, sort_keys=True, allow_nan=False))
        elif command == "insights":
            storage_insights.render(ui.View(fmt), report)
        elif command == "completion":
            # The shell definition must stay sourceable even when --format rich is requested.
            sys.stdout.write(report["script"])
        elif command == "help":
            storage_catalog.render(ui.View(fmt), report)
        else:
            render(ui.View(fmt), report)
        if command in {"doctor", "insights"} and fmt != "json":
            from storage_watch_cli import headline
            headline(ui.View(fmt), policy.ROOT)
        return 2 if report["status"] in {"blocked", "unknown", "recovery_required"} else 0
    except ERRORS as exc:
        error = dict(status="unknown", reason_code=reason(exc), command=command,
                     schema_version="storage-productivity/v1", as_of=now_utc(), execution_authorization=False)
        if command == "completion" and fmt != "json":
            print("Storage completion unavailable.", file=sys.stderr)
        elif fmt == "json":
            print(json.dumps(error, sort_keys=True))
        else:
            ui.View(fmt).field("Evidence unavailable", error["reason_code"], "warn")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
