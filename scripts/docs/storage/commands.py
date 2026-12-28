"""Join the Task graph to reviewed handler routes, never to CLI help output."""
from __future__ import annotations

import ast
import re

from storage.source import BASE, DEV, HOST, MODEL, clean, exact, selected, taskfiles

# Effect, prerequisite, stop / recovery. Never used by Task or admission.
EFFECTS = {
    "read": ("Read-only inspection", "Use current checkout evidence. No reservation or cleanup.",
             "Stop on unknown evidence. Keep the original records."),
    "console": ("Inspection with explicit refresh", "Use a TTY to browse. Observe needs a separate selection.",
                "Quit with q. A confirmed Observe can append evidence and trigger Watch."),
    "refresh": ("Evidence refresh", "Expect bounded ledger and derived writes. Observe can submit opted-in alerts.",
                "Inspect history before retry. Keep the last committed observation."),
    "config": ("Local configuration", "Only the current user should change preferences or scheduling.",
               "Review status and restore the previous setting. Disabling a timer leaves running work alone."),
    "ack": ("Local acknowledgement", "Requires one exact open occurrence. Writes advisory metadata.",
            "No resolution or undo implied. Inspect history for recurrence."),
    "send": ("Desktop delivery", "Requires explicit consent for one synthetic message and a ready adapter.",
             "A submission cannot be recalled. Inspect status before considering another."),
    "work": ("Producer work", "Requires explicit intent, tools, fresh admission and peak space.",
             "Leave protected outputs intact. Check R03 before restarting an interrupted run."),
    "settle": ("Recovery mutation", "Only the owning operator with exact source and terminal evidence may reconcile.",
               "Stop on conflict. Retain the journal and request Owner review."),
    "approve": ("Approval-bound effect", "Requires the exact separate Owner decision and matching custody.",
                "No generic undo. Preserve approval, pending state and receipt. Escalate uncertain effects."),
    "enroll": ("Workspace enrollment", "Confirm the private coordination domain with the Owner before changing links.",
               "Do not unlink a claim. Inspect R04 status and preserve both sides."),
    "fixture": ("Isolated validation", "Use an isolated Dev-PC test checkout. Budget scratch, bytecode and reports.",
                "Keep failed evidence. Let the fixture owner finalize its disposable work."),
    "protected": ("Protected qualification", "Use only the scoped Dev/Test runbook, pinned inputs and authorized lane. May write evidence, launch real work or use external tools.",
                  "Preserve signed records and workspaces. Resume only through the owning protocol."),
    "admin": ("Privileged setup or custody", "Separate Owner or administrator authorization required. May change protected state.",
              "Use the reviewed host recovery procedure. Never replay or edit trust records."),
    "unknown": ("UNREVIEWED", "Do not invoke.", "Review the wrapper, authority and handler before use."),
}

# Display gates are narrower than many direct Python parsers.
DISPLAY = ("format", "json", "interactive")
PRODUCT = {"doctor": (), "help": ("search",), "completion": ("shell",),
           "preflight": ("producer",), "insights": ("days",)}
WATCH = {
    "alerts": ("history", "severity", "rule", "state", "days", "page", "producer", "interactive"),
    "acknowledge": ("alert-id",), "enable": ("adapter", "minimum", "cooldown", "attempts", "recovery", "helper", "sha256"),
    "status": (), "disable": (), "test": (),
}
MANAGER = {"inventory": ("namespace", "manifest", "measure"), "history": ("cursor", "outcome"),
           "explain": (), "plan": ()}
RULES = {
    "storage_console": ("terminal", "console", "first", "Console menu or commands JSON. Returns last selection, 130 on interrupt."),
    "storage_report": ("terminal", "read", "terminal", "One JSON object on stdin, up to 512 KiB. Output is an unverified projection. Invalid input exits 2."),
    "dev_storage_r02_measurement": ("peaks", "read", "produce", "Measurement status and stage demand. Error exits 2."),
    "dev_storage_browser": ("producers", "work", "produce", "Mock browser run and terminal receipt. Inspect child exit_code. Setup errors can exit 2."),
    "dev_storage_package_producer": ("producers", "work", "produce", "Developer package outcome. Completed exits 0, other outcomes 2."),
    "dev_storage_cache_generation": ("producers", "work", "produce", "New cache generation and protected owner. Success 0, refusal 2."),
    "dev_storage_policy": ("policy", "read", "preserve", "Validation, decisions or one explanation. Read veto reasons even on exit 0."),
}
PRODUCERS = {
    "dev_storage_browser": "browser-tests", "dev_storage_package_producer": "source-packaging",
    "dev_storage_cache_generation": "developer-tool-cache", "run-docs-tests": "pocketlab-lite.docs-playwright",
    "release-dry-run": "release-dry-run",
}
PAGES = {
    "everyday": "Everyday storage commands", "operations": "Maintenance and producer commands",
    "recovery": "Policy, lifecycle and recovery", "baseline": "Hygiene and policy qualification",
    "assurance": "Producer assurance", "qualification": "Maintenance qualification",
    "adjacent": "Protected host and adjacent tasks",
}


def anchor(name):
    # Underscores are escaped to keep namespace boundaries unambiguous.
    return "task-" + name.replace("_", "__").replace(":", "_c_")


def category(name, effect, owner):
    if not exact(name):
        return "adjacent"
    if effect in {"fixture", "protected", "admin", "unknown"}:
        return "assurance" if ":p4:" in name else "qualification" if ":p5:" in name else "baseline"
    if owner in {"lifecycle", "policy", "recovery", "coordination"}:
        return "recovery"
    if owner in {"maintenance", "schedule", "producers", "peaks"} or effect not in {"read", "console"}:
        return "operations"
    return "everyday"


def declarations(src, module):
    path = DEV + module + ".py"
    result = {}
    for node in ast.walk(src.tree(path)):
        if (not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute)
                or node.func.attr != "add_argument" or not node.args):
            continue
        flag = node.args[0]
        if isinstance(flag, ast.Constant) and str(flag.value).startswith("--"):
            result[flag.value[2:]] = {kw.arg: kw.value for kw in node.keywords}
    return result


def dict_keys(src, module, key):
    for node in src.tree(DEV + module + ".py").body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == key:
            return sorted(ast.literal_eval(k) for k in node.value.keys)
    raise ValueError("Unknown choice set " + key)


def choice_values(src, module, flag, value):
    if flag == "format":
        return src.literal(DEV + "storage_terminal.py", "FORMATS")
    if flag == "namespace":
        return dict_keys(src, "dev_storage_inventory", "NAMESPACES")
    if flag == "producer":
        ids = src.literal(DEV + "dev_storage_reservation.py", "CANONICAL_PRODUCERS")
        routes = src.literal(DEV + "storage_productivity.py", "ROUTES")
        return sorted(ids[k] for k in (routes if module == "storage_productivity" else ids))
    if flag in {"severity", "minimum"}:
        return sorted(src.literal(DEV + "storage_watch_cli.py", "LEVEL").values())
    if flag == "rule":
        return src.literal(DEV + "storage_watch.py", "RULES")
    if flag == "stage":
        return dict_keys(src, "run-r01-live-qualification", "QL_V_STAGES")
    if flag == "role":
        return sorted(src.literal(DEV + "qualification_credentials.py", "ROLES"))
    if isinstance(value, ast.Call) and getattr(value.func, "id", "") == "range":
        lo, hi = map(ast.literal_eval, value.args)
        return [f"{lo}..{hi - 1}"]
    return ast.literal_eval(value) if value else []


def options(src, module, flags, required=()):
    if not flags:
        return {}
    decl = declarations(src, module)
    ui = declarations(src, "storage_terminal")
    result = {}
    for flag in flags:
        opts = decl.get(flag)
        if opts is None and flag in DISPLAY:
            opts = ui[flag]
        if opts is None and module == "qualification_machine_controller":
            for loop in ast.walk(src.tree(DEV + module + ".py")):
                if (isinstance(loop, ast.For) and isinstance(loop.iter, ast.Tuple)
                        and getattr(loop.target, "id", "") == "arg" and flag in ast.literal_eval(loop.iter)):
                    opts = {"type": ast.Name(id="Path")}
        if opts is None:
            raise ValueError(f"Undeclared option {module} --{flag}")
        action = getattr(opts.get("action"), "value", "")
        kind = "flag" if action.startswith("store_") else getattr(opts.get("type"), "id", "str")
        default = ast.literal_eval(opts["default"]) if "default" in opts else (
            False if action == "store_true" else None)
        values = choice_values(src, module, flag, opts.get("choices"))
        result[flag] = dict(kind=kind, default=default, choices=list(values),
                            repeat=action == "append",
                            required=flag in required or getattr(opts.get("required"), "value", False))
    return result


def route(src, row):
    name = row["name"]
    body = "\n".join(row["commands"])
    hits = re.findall(r"scripts/dev/(?:lite/)?([\w-]+)\.(?:py|sh|mjs)\b", body)
    handler = hits[-1] if hits else ""
    suffix = name.removeprefix(BASE).lstrip(":")
    action = name.split(":")[-1]
    forwarded = ".CLI_ARGS" in body
    wrapped = "--storage-task={{shellQuote .CLI_ARGS}}" in body
    flags, required, example = (), (), ""
    outcome = "Read the named handler report and preserve diagnostics on nonzero exit. No shared JSON contract."
    owner, effect, guide = "trust", "unknown", "contribute"
    if wrapped:
        flags = DISPLAY
        if handler == "storage_productivity":
            flags = DISPLAY[:2] + PRODUCT[action]
            owner, effect = ("insights" if action == "insights" else "terminal"), "read"
            guide = {"completion": "tools", "insights": "insights"}.get(action, "terminal")
            example = {"help": "--search recovery", "preflight": "--producer source-packaging",
                       "completion": "--shell bash", "insights": "--days 7"}.get(action, "--json")
            outcome = "storage-productivity/v1 status, as_of and command. Blocked, unknown or recovery_required exits 2. Completion defaults to shell text."
        elif handler == "storage_watch_cli":
            verb = "acknowledge" if action == "acknowledge" else action
            flags = DISPLAY[:2] + WATCH[verb]
            owner = "watch"
            effect = {"alerts": "read", "status": "read", "enable": "config", "disable": "config",
                      "acknowledge": "ack", "test": "send"}[verb]
            guide = "watch" if suffix.startswith("alerts") else "notifications"
            outcome = "storage-watch/v1 status and command. Failed, unavailable, uncertain or deferred exits 2. Only alerts permits interactive review."
        elif handler == "dev_storage_manager" and suffix.startswith("maintenance:"):
            owner = "schedule" if ":schedule:" in suffix else "maintenance"
            effect = {"status": "read", "preview": "read", "observe": "refresh",
                      "assisted": "refresh", "automatic": "refresh", "pause": "config",
                      "resume": "config", "enable": "config", "disable": "config"}[action]
            guide = "capacity"
            outcome = "Status or bounded maintenance result. Blocked exits 2, recovery_required 3. Busy or deferred may exit 0. Review only on preview and maintenance status."
        elif handler == "dev_storage_manager" and not suffix:
            handler = "storage_console"
            owner, effect, guide, outcome = RULES[handler]
        elif handler == "dev_storage_manager":
            flags += MANAGER[action]
            owner, effect, guide = "lifecycle", "read", "preserve"
            outcome = "Inventory, explanation, plan or history. Reasons, blocked state or unsuccessful operation can exit 2. History is fixed at 20 per page."
        elif handler in RULES:
            owner, effect, guide, outcome = RULES[handler]
        elif handler in {"dev_storage_p5_abandonment", "dev_storage_p5_retained_incomplete",
                         "dev_storage_p5_recovery", "dev_storage_r04_coordination"}:
            owner = "coordination" if "r04" in handler else "recovery"
            effect, guide = "read", "recover"
            if handler.endswith(("abandonment", "retained_incomplete")):
                flags += ("reservation",)
            outcome = "Review exact status and reason codes. Blocked, unresolved or ineligible cases can exit 2."
    elif handler in {"dev_storage_p5_recovery", "dev_storage_p5_abandonment",
                     "dev_storage_p5_retained_incomplete", "dev_storage_r04_coordination"}:
        owner = "coordination" if "r04" in handler else "recovery"
        guide = "recover"
        effect, flags = {
            "reconcile": ("settle", ("transaction",) if owner == "coordination" else ("reservation", "finalize-incomplete")),
            "enroll": ("enroll", ()), "proposal": ("read", ("reservation",)),
            "execute": ("approve", ("proposal", "approval")),
        }[action]
        outcome = "Structured status and reason codes. Non-eligible or blocked cases can exit 2. Proposal alone settles nothing."
    elif name in {"lite:test:docs", "lite:release:dry-run"}:
        owner, effect, guide = "producers", "work", "produce"
        if name == "lite:release:dry-run":
            handler = "release-dry-run"
    elif name == "lite:dev:scratch:prepare":
        owner, effect, guide = "history", "config", "platforms"
        outcome = "Internal scratch preparation. Stop the parent on filesystem or custody failure."
    elif name == "lite:playwright:preflight":
        owner, effect, guide = "producers", "refresh", "produce"
        outcome = "Browser path and version evidence. No P5 reservation."
    elif name.startswith(HOST + ":") or ":r01:live:" in name:
        effect = "protected"
        if ":regression:" in name or action == "regression":
            effect = "fixture"
        elif action in {"setup", "os", "authorize", "rotate", "revoke", "archive", "fresh-bootstrap",
                        "fresh-establish", "admin-request", "upgrade-review-package"} or "sudo " in body:
            effect = "admin"
        if forwarded:
            flags = ("json",)
            if handler == "run-r01-live-qualification":
                if action in {"qualify", "resume"}:
                    flags += ("stage",)
                if action == "setup":
                    flags += ("install-os-prerequisites",)
            if handler == "qualification_host_enrollment" and action.endswith("review-package"):
                flags += ("output",)
                required = ("output",)
            if handler == "qualification_credentials":
                required = ("role", "current-public-key", "review-digest", "review-attestation")
                if action == "rotate":
                    required += ("replacement-public-key",)
                flags = required
                outcome = "Credential change requires independent review. Expiry applies to renew only. Preserve trust history."
            if handler == "qualification_machine_controller":
                flags = ("run-root",) + {"machine-prepare": (), "machine-revoke": ("confirm-recovery-disposed",),
                        "machine-activate": ("authorization", "promotion-public-key", "recovery-authorization", "recovery-public-key")}[action]
        if handler in {"run-r01-live-qualification", "run-p5-qualification"}:
            outcome = "Check readiness, stage status and authorization separately. A blocked or incomplete run can exit 2. Never infer full qualification from a stage."
    elif suffix == "p5:r01:validate-result":
        owner, effect, guide = "allocation", "fixture", "contribute"
        outcome = "Pass one saved benchmark JSON path after --. Validation only."
        example = "<BENCHMARK_JSON>"
    elif exact(name):
        owner = ("producers" if suffix.startswith("p4:") else "lifecycle" if suffix.startswith("p3:")
                 else "allocation" if suffix.startswith("p5:r01:") else "peaks" if ":r02:" in suffix
                 else "recovery" if ":r03:" in suffix else "coordination" if ":r04:" in suffix
                 else "maintenance" if suffix.startswith("p5:") else "watch" if suffix.startswith("watch:")
                 else "terminal" if suffix.startswith(("terminal:", "productivity:")) else "policy")
        if ("-m pytest" in body and not re.search(r"(?m)^.*?scripts/dev/lite/[\w-]+\.py (?:export|admit-|review-|qualify-)", body)
                or suffix == "p2:regression" or "dev_storage_r01_benchmark.py" in body):
            effect = "fixture"
            outcome = "Read the selected test or benchmark summary. Pytest 0 means selected tests passed, 1 failures, 5 no tests. Timeout or skip needs separate disposition."
        if handler.startswith(("dev_storage_p4_", "dev_storage_c3_", "dev_storage_case_runner",
                               "dev_storage_c2_c3_handoff", "dev_storage_accounting_enforcement",
                               "dev_storage_qualification_preflight", "r01_")) and (
                "-m pytest" not in body or handler == "dev_storage_c2_c3_handoff" and "handoff.py " in body and "--" in body):
            effect = "protected"
            outcome = "Source or qualification report only. Check the selected workstream, custody and evidence before claiming an effect."
        if suffix in {"p5:r01:package-q:handover", "p4:c3:qualify", "release:syft:actual"}:
            effect = "protected"
    if suffix in {"p4:c2:c3:handoff", "p4:c3:current-source", "p4:c3:authority", "p4:c3:reviewer"}:
        effect = "protected"
    if forwarded and not flags and not example:
        effect = "unknown"
    if effect != "unknown" and wrapped and handler not in {"storage_watch_cli", "storage_productivity"}:
        if "task_args" not in src.read(DEV + handler + ".py"):
            raise ValueError("Missing display boundary " + name)
    opts = {} if effect == "unknown" else options(src, handler, flags, required)
    if handler == "storage_watch_cli" and action in {"enable", "test", "status"}:
        outcome += " Windows and macOS require independent POCKETLAB_WATCH_HELPER and POCKETLAB_WATCH_SHA256. WSL2 also requires WSL_INTEROP."
    if handler == "storage_watch_cli" and action == "enable":
        outcome += " Cooldown 60–86400 seconds. Attempts 1–3. Enable replaces the previous waiting queue."
    if suffix == "inventory":
        outcome += " Supply at most 32 repo-relative manifests. Measurement uses bounded metadata."
    if suffix == "plan":
        outcome += " POCKETLAB_STORAGE_ACTION choices · " + ", ".join(sorted(
            src.literal(DEV + "dev_storage_planning.py", "ACTIONS"))) + ". A plan grants no approval."
    if handler == "storage_productivity" and action == "help":
        outcome += " Search accepts at most 80 printable characters."
    if not example:
        example = " ".join("--" + opt + ("" if spec["kind"] == "flag" else " <" + opt.upper() + ">")
                           for opt, spec in opts.items() if spec["required"])
    inputs = sorted(set(re.findall(r"\b(?:POCKETLAB_[A-Z0-9_]+|OWNER_(?:PUBLIC|PRIVATE)_KEY)\b", body)))
    sources = sorted(set(re.findall(r"(?:scripts/dev/|tests/)[\w./-]+\.(?:py|sh|mjs)\b", body)) & src.tracked)
    for path in sources:
        src.read(path)
    page = category(name, effect, owner)
    return dict(page=page, owner=owner, guide=guide, effect=effect, options=opts, handler=handler,
                outcome=outcome, example=example, inputs=inputs, sources=sources,
                producer=PRODUCERS.get(handler), forwarding="quoted" if wrapped else "direct" if forwarded else "fixed")


def inventory(src, strict=True):
    rows = selected(taskfiles(src))
    reviewed = src.yaml(MODEL)["review"]
    for name, row in rows.items():
        if (not re.fullmatch(r"[\w:.-]+", name) or not isinstance(row["spec"].get("desc"), str)
                or not row["spec"]["desc"].strip()):
            raise ValueError("Missing task identity or description " + name)
        try:
            row.update(route(src, row))
        except KeyError as exc:
            if strict:
                raise ValueError("Review new command route " + name) from exc
            row.update(route(src, dict(row, commands=[])))
        if row["source"] not in reviewed and exact(name):
            row["effect"] = "unknown"
        if strict and (row["effect"] == "unknown" or (exact(name) and row["source"] not in reviewed)):
            raise ValueError("Unreviewed task " + name)
        if strict and row["effect"] == "read" and row["deps"]:
            raise ValueError("Review effects of dependency " + name)
        clean(row["spec"]["desc"])
    return rows
