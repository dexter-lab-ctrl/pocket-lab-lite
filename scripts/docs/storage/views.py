"""Markdown, Graphviz and Mermaid views of reviewed source relationships."""
from __future__ import annotations

import ast
import json
import re
from collections import defaultdict
from pathlib import PurePosixPath

import jsonschema

from storage.commands import EFFECTS, PAGES, anchor
from storage.source import BASE, CONTRACT, DEV, GIT, ROOT, clean, exact

DOC = "docs/generated/development/storage/"
ART = "docs/assets/development-storage/"
GUIDE = "../../../development/storage/"
OVERVIEW = {
    "system": ("Development storage system map", "Start at the developer. Task connects the checkout to local producers. P0 investigated accumulation, P0.5 recorded emergency relief, P1A narrowed cleanup to owned scratch and P1B reconciled historical inventory. No diagram grants automatic compaction."),
    "lifecycle": ("Policy and lifecycle", "P2 applies protection before eligibility. P3 binds a reviewed plan to identity, action, provider, clock and custody. Never use a preservation receipt as a retirement approval."),
    "producers": ("Producer integration and authority", "Inspect the namespace owner, supported profile, references and active leases together. A producer can write a report without being authorized to retire it."),
    "maintenance": ("P5 maintenance and R01–R05", "Observe collects facts. Assisted can prepare review material. Automatic has a separate authorization gate. The default allowlist is empty. The scheduled path selects Observe only."),
    "data": ("SQLite, journals and evidence", "R01 owns accounting proofs. Watch owns a derived alert store. Insights uses separate bounded JSON. Neither derived store can settle a reservation or replace a receipt."),
    "trust": ("Trust and deployment", "Developer identity, protected qualification custody and external providers have separate owners. QTC host enrollment, QL-I readiness and QL-V execution are distinct. A review grant cannot authorize a run."),
}


def link(path, label=None):
    return f"[{label or PurePosixPath(path).name}]({GIT}/blob/main/{path})"


def table(header, rows):
    def line(row):
        return "| " + " | ".join(str(x).replace("|", r"\|").replace("\n", " ") for x in row) + " |"
    return "\n".join([line(header), line(["---"] * len(header)), *map(line, rows)]) + "\n"


def details(label, body):
    return '??? info "' + label + '"\n\n' + "\n".join("    " + s if s else "" for s in body.splitlines()) + "\n"


def diagram_assets(key, view, components, *, assurance=False):
    art = "docs/assets/development-assurance/" if assurance else ART
    domain = "development-assurance" if assurance else "development-storage"
    from graphviz_renderer import render_graph_pair
    from icon_registry import load_registry

    icons = load_registry()
    nodes, edges = {}, []
    groups = {"local": "Local checkout", "user": "Current user", "external": "External boundary",
              "protected": "Protected host"}
    for i, (a, label, b) in enumerate(view["edges"]):
        for cid in (a, b):
            name, icon, zone, role, _ = components[cid]
            if icon not in icons:
                raise ValueError("Unknown icon " + icon)
            nodes[cid] = dict(name=name, responsibility=role, icon=icon, security_boundary=zone,
                              category={"developer": "actor", "terminal": "ui", "allocation": "database",
                                        "policy": "decision", "watch": "database"}.get(cid, "process"),
                              runtime_location=groups[zone], documentation_domain=domain)
        edges.append(dict(id=f"{key}-{i:02}", source=a, label=label, target=b,
                          kind="evidence" if a in {"trust", "allocation", "history"} else "control"))
    outputs, fallback = render_graph_pair(
        graph_id=("assurance-" if assurance else "storage-") + key, title=view["title"], description=view["summary"],
        component_ids=sorted(nodes), connections=edges, icons=icons,
        model={"components": nodes, "boundaries": {k: {"name": v} for k, v in groups.items()}},
        existing_outputs={
            f"{theme}.svg": ROOT / art / key / f"{theme}.svg"
            for theme in ("light", "dark")
        },
    )
    if fallback:
        raise ValueError("Review unresolved diagram assets")
    return {art + key + "/" + name: text for name, text in outputs.items()}


def architecture(src, model, render=diagram_assets):
    parts, files = defaultdict(list), {}
    components = model["components"]
    for key, view in {**model["maps"], **model["flows"]}.items():
        out = parts[view["page"]]
        out.extend([f'## {view["title"]} {{#view-{key}}}', view["summary"]])
        if "edges" in view:
            files.update(render(key, view, components))
            path = "../../../assets/development-storage/" + key
            from architecture_pages import _diagram
            out.append(_diagram(key, view["summary"], storage=True))
            out.append(f"[Light SVG]({path}/light.svg) · [Dark SVG]({path}/dark.svg)")
            out.append("Open either SVG for component links. Solid arrows show interactions, dotted arrows show evidence. Boxes group ownership.")
            sources = sorted({components[c][-1] for a, _, b in view["edges"] for c in (a, b)})
        else:
            lines = ["stateDiagram-v2" if key == "transaction" else "flowchart TD",
                     '    accTitle: ' + view["title"], '    accDescr: ' + view["summary"]]
            for a, label, b in view["steps"]:
                if key == "transaction":
                    lines.append(f"    {a} --> {b}: {label}")
                else:
                    lines.append(f'    {a} -->|"{label}"| {b}')
            out.append("```mermaid\n" + "\n".join(lines) + "\n```")
            out.append("Follow the labelled transitions. These names explain decisions, not literal API values.")
            sources = sorted({src.reference(ref) for ref in view["refs"]})
        rows = view.get("steps", view.get("edges"))
        out.append(details("Read the path as text", table(["From", "Condition or interaction", "To"], rows)))
        out.append("Sources · " + " · ".join(link(p) for p in sources))
    for page, contract, field in (
            ("lifecycle", "p3-operation", "state"), ("maintenance", "p5-r03-recovery-status", "status"),
            ("maintenance", "p5-r04-coordination", "state"), ("data", "storage-watch", "status"),
            ("system", "storage-productivity", "status")):
        path = CONTRACT + contract + ".schema.json"
        states = src.json(path)["properties"][field]["enum"]
        parts[page].append(f"**{contract} · {field}** · {link(path)}\n\n" + ", ".join(f"`{s}`" for s in states))
    parts["system"].append("## Component catalog")
    for key, (name, _, zone, role, path) in sorted(components.items()):
        parts["system"].append(f"### {name} {{#component-{key}}}\n\n{role}. Boundary **{zone}**. {link(path)}")
    parts["system"].append("[Runtime component catalog](../../production/architecture/component-catalog.md) · [Codebase Map](../knowledge/codebase-map.md)")
    parts["trust"].append(f"[Platform prerequisites]({GUIDE}platforms.md) · [Evidence scope](evidence.md)")
    parts["maintenance"].append(f"[Check capacity]({GUIDE}capacity.md) · [Recover an interrupted run]({GUIDE}recover.md)")
    parts["lifecycle"].append(f"[Review a plan]({GUIDE}preserve.md) · [Configuration](configuration.md)")
    return parts, files


def ddl(text):
    tables, relations = {}, []
    for stmt in text.split(";"):
        stmt = " ".join(stmt.split())
        if not stmt or stmt.startswith("CREATE INDEX "):
            continue
        match = re.fullmatch(r"CREATE TABLE (\w+) \((.*)\)", stmt)
        if not match or match[1] in tables:
            raise ValueError("Review changed DDL grammar")
        name, fields = match.groups()
        columns = re.findall(r"(?:^|,)\s*(\w+) (INTEGER|BLOB|TEXT)\b", fields)
        if not columns:
            raise ValueError("Missing table fields")
        tables[name] = columns
        for parent in re.findall(r"REFERENCES (\w+)\(", fields):
            relations.append((parent, name))
    if not tables or any(parent not in tables for parent, _ in relations):
        raise ValueError("Unresolved SQLite relation")
    return tables, relations


def data(src):
    for title, module in (("R01 accounting", "dev_storage_accounting_sqlite"), ("Watch outbox", "storage_watch_db")):
        path = DEV + module + ".py"
        raw = src.literal(path, "SCHEMA")
        tables, relations = ddl(raw)
        yield f"## {title} {{#schema-{module}}}"
        yield ("Only declared foreign keys are drawn. Read the parent on the left. "
               + ("An event can have at most one delivery row. " if module == "storage_watch_db" else "")
               + "A shared field name alone establishes no foreign key.")
        lines = ["erDiagram", "    accTitle: " + title, "    accDescr: Schema declarations and explicit references only"]
        for name, cols in tables.items():
            lines.extend([f"    {name} {{", *[f"        {typ} {col}" for col, typ in cols], "    }"])
        for parent, child in relations:
            cardinality = "o|" if child == "notification_deliveries" else "o{"
            lines.append(f"    {parent} ||--{cardinality} {child} : references")
        yield "```mermaid\n" + "\n".join(lines) + "\n```"
        yield details("Columns, constraints and indexes", "```sql\n" + raw.strip() + "\n```")
        yield "Schema owner · " + link(path)
    yield """## Durability and recovery

R01 publishes a generation only after checking coverage, source and dirty revisions. Its generation and namespace records are associated by protocol. Watch writes an event and any eligible outbox entry atomically. The claim precedes delivery and the outcome follows it. Interrupted attempts can remain uncertain.

P3 operations, approval and receipts remain separate from derived history. R02 rollover and R03 settlement retain pending and terminal evidence. R04 binds local intent to the shared transaction. Never restore a database alone to resolve these journals. Preserve all sides and request review."""
    yield " · ".join(link(CONTRACT + s + ".schema.json") for s in (
        "p3-operation", "p3-receipt", "p5-r02-measurement-rollover-pending", "p5-r03-retained-incomplete-receipt",
        "p5-r04-local-intent", "p5-r04-coordination"))
    yield f"[Watch transitions]({GUIDE}watch.md) · [Reading trends]({GUIDE}insights.md)"


def settings(src, name):
    value = src.json(CONTRACT + name + ".json")
    schema = src.json(CONTRACT + name + ".schema.json")
    jsonschema.Draft202012Validator(schema).validate(value)
    return value, schema


def flatten(value, rule, prefix=""):
    for key, val in sorted(value.items()):
        item = rule.get("properties", {}).get(key, {})
        if isinstance(val, dict):
            yield from flatten(val, item, prefix + key + ".")
        else:
            bounds = [f"{k}={item[k]}" for k in ("const", "enum", "minimum", "maximum", "type") if k in item]
            yield ("`" + prefix + key + "`", "`" + json.dumps(val) + "`", ", ".join(bounds) or "See enclosing schema")


def configuration(src):
    yield """These values come from the tracked contracts. Current-user state can change pause, timer and delivery settings. Read the effective status before acting. Policy changes need repository review and invalidate prior bindings. Never migrate records by changing a version field.

Bytes measure allocation and capacity. Logical file length can overstate sparse allocation and duplicate linked content. Percentages are separate watermarks or inode floors. A null retention or budget supplies no automatic permission. See [pressure decisions](../../../development/storage/capacity.md)."""
    for name in ("policy", "p5-maintenance"):
        value, schema = settings(src, name)
        yield "## " + name
        yield link(CONTRACT + name + ".json") + " · " + link(CONTRACT + name + ".schema.json")
        yield table(["Field and unit", "Tracked value", "Direct constraint"], flatten(value, schema))
    if value["automation_enabled"] or value["schedule_enabled"] or value["automation_allowlist"]:
        raise ValueError("Revisit automation claims")
    yield "## Local limits and overrides"
    limits = DEV + "dev_storage_accounting_sqlite.py"
    yield table(["R01 limit", "Source value"], [(key, src.literal(limits, key)) for key in (
        "SCHEMA_VERSION", "PAGE_SIZE", "MAX_PAGES", "MAX_RECORDS", "MAX_MEMBERS", "MAX_ROW_BYTES")])
    yield ("Multiply page size by maximum pages for the ledger ceiling. " + link(limits) +
           ". Watch defaults to off. Review [adapter options](operations.md) and inspect "
           "[current-user settings](../../../development/storage/notifications.md). " +
           "Use the [profile limits](" + GIT + "/blob/main/" + DEV + "dev_storage_profiles.py) for per-class limits.")
    yield "## Full-peak planning allowances"
    reservations = DEV + "dev_storage_reservation.py"
    peaks = assignment(src, reservations, "PEAKS")
    yield ("Expressions from " + link(reservations) + ". GIB is 1024³ bytes. These allowances include staging. "
           "They are neither observed maxima nor user overrides.")
    yield table(["Producer route", "Peak bytes", "Peak inodes"],
                [(ast.literal_eval(k), ast.unparse(v.elts[0]), ast.unparse(v.elts[1]))
                 for k, v in zip(peaks.keys, peaks.values)])
    yield "## Contract directory"
    rows = []
    for path in sorted(src.tracked):
        if re.fullmatch(CONTRACT + r"[\w.-]+\.schema\.json", path):
            doc = src.json(path)
            fields = doc.get("properties", {})
            version = fields.get("schema_version", {})
            rows.append([link(path), version.get("const", version.get("enum", "See contract")),
                         ", ".join(doc.get("required", [])) or "Conditional or nested"])
    yield table(["Schema owner", "Declared version", "Top-level required fields"], rows)


def assignment(src, path, key):
    for node in src.tree(path).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == key:
            return node.value
    raise ValueError("Missing declaration " + key)


def profiles(src):
    path = DEV + "dev_storage_profiles.py"
    activation = DEV + "dev_storage_activation.py"
    declared = assignment(src, path, "PROFILES")
    yield "## Resource profiles and activation"
    yield ("Limits are code expressions in " + link(path) + ". MIB and GIB use powers of 1024. "
           "A class still needs current, separately scoped " + link(activation, "activation evidence") + ".")
    for k, v in zip(declared.keys, declared.values):
        yield details(src.literal(path, k.id), table(["Limit", "Expression"],
                      [(ast.literal_eval(field), ast.unparse(value)) for field, value in zip(v.keys, v.values)]))
    base = sorted(ast.literal_eval(assignment(src, activation, "SCOPES").args[0]))
    extra = next(n for n in src.tree(activation).body if getattr(n, "name", "") == "scopes_for")
    cache_only = {ast.literal_eval(v) for n in ast.walk(extra) if isinstance(n, ast.Set) for v in n.elts}
    if not cache_only:
        raise ValueError("Revisit activation scopes")
    yield ("Base P4 scopes · " + ", ".join(base) + ". Additional cache-only scopes · "
           + ", ".join(sorted(cache_only)) + ". Recovery remains bound to the original capability.")
    yield table(["Component producer", "Summary class"],
                [(key, row[0]) for key, row in src.literal(path, "COMPONENTS").items()])
    yield ("Docs and browser summaries use `" + src.literal(activation, "SUMMARY_CLASS") +
           "`, with `" + src.literal(activation, "REPORT_CLASS") + "` for qualifying report trees. "
           "Source packages use `" + src.literal(path, "PACKAGE_CLASS") + "`. Tool caches use `" +
           src.literal(path, "CACHE_CLASS") + "`.")


def producers(src):
    yield from profiles(src)
    registry, _ = settings(src, "producer-registry")
    derived = src.json(CONTRACT + "derived-producer-registry.json")
    if derived["execution_authorization"] is not False:
        raise ValueError("Derived producer changed authority")
    ids = set()
    yield "## Ownership by namespace"
    yield ("Match by `" + registry["ownership_precedence"] + "`. Registration describes accountability. "
           "Actual operations additionally require a supported class, current activation and no veto. "
           + link(CONTRACT + "producer-registry.json") + " · " + link(DEV + "dev_storage_profiles.py"))
    for item in registry["producers"] + derived["producers"]:
        pid = item["producer_id"]
        if pid in ids:
            raise ValueError("Duplicate producer " + pid)
        ids.add(pid)
        yield f"### {pid} {{#producer-{pid}}}"
        yield table(["Responsibility", "Declared scope"], [(k.replace("_", " "), ", ".join(v) if isinstance(v, list) else v)
              for k, v in item.items() if k not in {"producer_id", "source_contract", "schema_versions"}])
        refs = item.get("source_contract", [])
        if refs:
            yield details("Contracts and versions", " · ".join(link(p) if p in src.tracked else f"`{p}`" for p in refs)
                          + "\n\n" + ", ".join(item.get("schema_versions", [])))
    yield ("Derived stores · " + link(CONTRACT + "derived-producer-registry.json") +
           ". The release-dry-run reservation label is a separate admission identity. "
           "Never infer a P4 producer profile from that label.")
    yield f"[Managed work]({GUIDE}produce.md) · [Read accounting](data.md)"


def evidence(model):
    yield """Read this as a history of **Single-Owner Dev/Test** decisions. PR links lead to the reporting maintainer's record. The UTC date belongs to the merge. The source column identifies the cited candidate, executable or final merge where specified. A tree is unknown when a reviewed binding was unavailable.

P0/P0.5 investigated accumulation and emergency relief. P1B reconciled prior inventory. See [historical evidence](../../../development/developer-storage-lifecycle.md). No release, NAS activation, VHDX compaction, independent-host, P6/P7 or production result follows from this history. Local state today is unknown."""
    rows, provenance = [], []
    for pr, date, merge, source, tree, topic, owner, status, claim, limit, comment in model["evidence"]:
        url = f"{GIT}/pull/{pr}" + (f"#issuecomment-{comment}" if comment else "")
        rows.append([f"[#{pr}]({url}) · {date}", f"[{topic}](system.md#component-{owner})",
                     status, claim, limit])
        provenance.append([pr, f"[{merge}]({GIT}/commit/{merge})", f"[{source}]({GIT}/commit/{source})", tree or "Unknown"])
    yield table(["PR and date", "Component", "Scope", "Reported evidence", "Limit"], rows)
    yield details("Commit and tree bindings", table(["PR", "Merge", "Cited source", "Cited tree"], provenance))
    yield """Read later decisions only within their scope. R03 package settlement does not qualify every controller. One Windows notification does not prove a future scheduled submission. The handbook itself requires separate qualification.

[Consolidated R05 record](../../../development/developer-storage-r05-consolidated-qualification.md) · [Standard closure](../../../development/p4-stage-2c-standard-qualification-closure-2026-12-13.md) · [Contributor procedure](../../../development/storage/contribute.md)"""


def reason_index(src):
    routes = {}
    policy = DEV + "dev_storage_policy.py"
    for item in ("REFERENCE_REASONS", "SIGNAL_REASONS"):
        for key, code in src.literal(policy, item).items():
            routes[code] = ("Protection", "P2 veto or review signal for " + key.replace("_", " "), "inventory", policy)
    recovery = CONTRACT + "p5-r03-recovery-status.schema.json"
    for code in src.json(recovery)["$defs"]["r03_reason_code"]["enum"]:
        routes[code] = ("R03 status", "Check the original slot for " + code[7:].replace("_", " ").lower(),
                        "p5:r03:status", recovery)
    cli = DEV + "storage_watch_cli.py"
    for code in src.literal(cli, "ERRORS"):
        routes[code] = ("Watch", "Alert store or request is " + code[6:].lower().replace("_", " "),
                        "notifications:status", cli)
    # HELP ends with **ui.GUIDE. Resolve just the literal keys, never evaluate Python.
    for node in src.tree(cli).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "HELP":
            for key, value in zip(node.value.keys, node.value.values):
                if key is not None:
                    routes[ast.literal_eval(key)] = ("Watch transition", ast.literal_eval(value), "alerts", cli)
    display = DEV + "storage_terminal.py"
    for code, explanation in src.literal(display, "GUIDE").items():
        action = ("p5:r04:status" if "R04" in code else "p5:r03:status" if "RESERVATION" in code
                  else "history" if "UNRESOLVED_OPERATION" in code else "maintenance:schedule:status"
                  if "SYSTEMD" in code else "maintenance:preview" if "P5_ACCOUNTING" in code else "doctor")
        routes[code] = ("Terminal", explanation, action, display)
    return routes


def task_link(item, label=None):
    name = item["name"]
    return f"[{label or name}]({item['page']}.md#{anchor(name)})"


def reason_page(reasons, rows):
    yield ("Use the severity in the actual finding. A code alone cannot establish freshness, outcome or authorization. "
           "This index covers terminal guidance, Watch explanations, P2 signals and R03 status codes. "
           "For an unfamiliar code preserve the report and [start with the symptom](" + GUIDE + "troubleshooting.md).")
    yield table(["Code", "Source and scope", "Condition", "Inspect next"],
                [(f"`{code}`", link(path, scope), text, task_link(rows[BASE + ":" + action], action))
                 for code, (scope, text, action, path) in sorted(reasons.items())])


def option_rows(options):
    for key, opt in options.items():
        rule = "required" if opt["required"] else "optional"
        if opt["repeat"]:
            rule += ", repeatable"
        values = ", ".join(str(x) for x in opt["choices"]) or "—"
        default = opt["default"]
        yield [f"`--{key}`", opt["kind"], rule, "unset" if default is None else f"`{json.dumps(default)}`", values]


SAMPLES = "tests/fixtures/docs/development-storage.json"


def samples(src):
    examples = src.json(SAMPLES)
    for command, contract in (("preflight", "storage-productivity"), ("alerts", "storage-watch")):
        sample = examples[command]
        if sample["command"] != command or sample["execution_authorization"] is not False:
            raise ValueError("Unsafe command fixture")
        schema = src.json(CONTRACT + contract + ".schema.json")
        jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(sample)
    return examples


def preflight_states(src):
    path = DEV + "storage_productivity.py"
    fn = next(n for n in src.tree(path).body if getattr(n, "name", "") == "preflight")
    maps = [ast.literal_eval(n.func.value) for n in ast.walk(fn)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get"
            and isinstance(n.func.value, ast.Dict)]
    mapping, = [m for m in maps if "healthy" in m and "recovery_required" in m]
    states = {mapping.get(k, k) for k in src.literal(path, "PRIORITY") if k != "disabled"}
    if not states <= set(src.json(CONTRACT + "storage-productivity.schema.json")["properties"]["status"]["enum"]):
        raise ValueError("Unknown advisory preflight status")
    return sorted(states)


def references(rows, reasons, examples, states):
    index = " · ".join(f"[{title}]({slug}.md)" for slug, title in PAGES.items())
    counter = sum(exact(name) for name in rows)
    for page, title in PAGES.items():
        yield page, f"{counter} storage definitions and {len(rows) - counter} adjacent definitions across the reference. {index}"
        yield page, ("Run from the Linux checkout with Task and the locked development environment. "
                     "A Task error may wrap the handler exit. Exit 0 alone never grants permission. "
                     "Templates marked with angle brackets describe prerequisites, not commands to paste. "
                     "Read [platforms](" + GUIDE + "platforms.md) and [qualification limits](evidence.md) first.")
        items = [r for r in rows.values() if r["page"] == page]
        yield page, table(["Task", "Boundary"], [(task_link(t), EFFECTS[t["effect"]][0]) for t in items])
        for t in items:
            effect = t["effect"]
            title, prerequisite, stop = EFFECTS[effect]
            name = t["name"]
            yield page, f"## `{name}` {{#{anchor(name)}}}"
            yield page, clean(t["spec"]["desc"]) + "."
            yield page, f"**{title}** · {prerequisite} {stop}"
            if t["handler"] == "storage_productivity" and name.endswith(":preflight"):
                yield page, ("Advisory full-peak estimate. The producer rechecks capacity and creates any reservation. "
                             "Possible dispositions · " + ", ".join(f"`{s}`" for s in states) + ". "
                             "A missing measurement cannot reduce initial demand.")
            for action, sample in examples.items():
                if name == BASE + ":" + action:
                    yield page, ("Illustration from " + link(SAMPLES, "synthetic fixtures") +
                                 ". No live observation.\n\n```json\n" +
                                 json.dumps(sample, indent=2, sort_keys=True) + "\n```")
            if t["internal"]:
                yield page, "Internal dependency only. Invoke the owning public workflow."
            else:
                args = t["example"]
                template = "task " + name + (" -- " + args if args else "")
                if effect not in {"read", "console"} or t["inputs"] or not exact(name):
                    template = "<reviewed prerequisites> " + template
                yield page, "Invocation · `" + template + "`"
            forwarding = {"fixed": "Fixed wrapper. No forwarded options.",
                          "direct": "Arguments after `--` go directly to the fixed subcommand. Use trusted inputs only.",
                          "quoted": "Options after `--` are parsed as one quoted Task argument."}[t["forwarding"]]
            if "format" in t["options"]:
                forwarding += " Select only one of `--json` and `--format`. Unset uses the handler's TTY or pipe default."
            yield page, forwarding + " " + t["outcome"]
            if t["options"]:
                yield page, table(["Option", "Type", "Use", "Parser default", "Choices"], option_rows(t["options"]))
            if "interactive" in t["options"]:
                yield page, ("Interactive display requires a suitable TTY and a review-enabled path. "
                             "JSON and protected contexts suppress rich review. The flag adds no action.")
            if t["inputs"]:
                yield page, "Wrapper inputs (names only) · " + ", ".join(f"`{x}`" for x in t["inputs"])
            if t.get("editor"):
                yield page, "VS Code · " + link(".vscode/tasks.json", t["editor"])
            if t["aliases"]:
                yield page, "Aliases · " + ", ".join(f"`{x}`" for x in t["aliases"])
            deps = [task_link(rows[d]) for d in t["deps"]]
            if deps:
                yield page, "Prerequisites and nested calls · " + ", ".join(deps)
            if t["producer"]:
                pid = t["producer"]
                yield page, "Producer · " + (f"[{pid}](producers.md#producer-{pid})" if pid != "release-dry-run"
                                              else "release-dry-run (reservation label)")
            ctx = t["owner"]
            group = {"policy": "policy", "lifecycle": "p3-plan", "producers": "producer-registry",
                     "watch": "storage-watch", "terminal": "storage-productivity", "insights": "storage-productivity",
                     "maintenance": "p5-maintenance-result", "recovery": "p5-r03-recovery-status",
                     "peaks": "p5-r02-measurement", "coordination": "p5-r04-coordination",
                     "trust": "qli-run-state", "schedule": "p5-maintenance"}.get(ctx, "facts")
            codes = sorted(c for c, (_, _, task, _) in reasons.items() if BASE + ":" + task == name)
            related = [task_link(row) for row in rows.values() if row["owner"] == ctx
                       and row["effect"] in {"read", "fixture"} and row["name"] != name]
            refs = [link(t["source"]), *[link(path) for path in t["sources"]]]
            yield page, (f"[Guide]({GUIDE}{t['guide']}.md) · [Component](system.md#component-{ctx}) · "
                         f"{link(CONTRACT + group + '.schema.json', 'Related contract')} · [Reasons](reasons.md)")
            info = ["Source and fixture entry points · " + " · ".join(refs)]
            if codes:
                info.append("Inspection route for " + ", ".join(f"`{c}`" for c in codes))
            if related:
                info.append("Related inspection or validation · " + related[0])
            yield page, details("Trace the wrapper", "\n\n".join(info))
