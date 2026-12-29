"""Read task metadata only. Never evaluate templates, scripts or environment values."""
import os
import re
import stat

import yaml

import dev_storage_policy as p
from storage_terminal import GUIDE, safe

BASE = "lite:dev:storage"
NAME = re.compile(r"lite:dev:storage(?::[a-z0-9][a-z0-9-]*)*")
CATEGORIES = ("Everyday storage monitoring", "Diagnostics and preflight",
              "Maintenance review and insights", "Producer operations",
              "Policy and lifecycle administration", "Recovery and coordination",
              "Qualification and regression")
INPUTS = {
    "alerts:acknowledge": "--alert-id ID", "notifications:enable": "--adapter linux",
    "preflight": "--producer source-packaging",
    "completion": "--shell bash",
    "terminal:summary": "sanitized JSON on stdin",
    "p5:r03:reconcile": "--reservation ID",
    "p5:r04:reconcile": "--transaction ID",
    "p5:r03:retained-incomplete:execute": "--proposal PATH --approval PATH",
    "p5:r01:validate-result": "benchmark JSON path",
}
OPTIONS = {
    "alerts": "--history --severity critical",
    "help": "--search recovery", "insights": "--days 7", "history": "--outcome interrupted",
    "inventory": "--namespace browser", "p5:r03:reconcile": "--finalize-incomplete",
}


def tasks(root):
    fd = os.open(root / "Taskfile.yml", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Invalid Taskfile")
        raw = stream.read(512 * 1024 + 1)
    if len(raw) > 512 * 1024:
        raise ValueError("Oversize Taskfile")
    try:
        # Task templates remain inert strings. Reject YAML references and
        # duplicate keys rather than silently resolving ambiguous definitions.
        class Metadata(yaml.SafeLoader):
            def compose_node(self, parent, index):
                if self.check_event(yaml.AliasEvent):
                    raise ValueError("Unexpected alias")
                return super().compose_node(parent, index)

            def construct_mapping(self, node, deep=False):
                result = super().construct_mapping(node, deep)
                if len(result) != len(node.value):
                    raise ValueError("Duplicate task metadata")
                return result

        definitions = yaml.load(raw, Loader=Metadata)["tasks"]
    except yaml.YAMLError as exc:
        raise ValueError("Invalid task definitions") from exc
    result = {}
    if not isinstance(definitions, dict):
        raise ValueError("Missing task metadata")
    for name, spec in definitions.items():
        if not isinstance(name, str):
            raise ValueError("Invalid task metadata")
        if name != BASE and not name.startswith(BASE + ":"):
            continue
        if len(name) > 120 or not NAME.fullmatch(name):
            raise ValueError("Invalid task name")
        if not isinstance(spec, dict):
            raise ValueError("Invalid task metadata")
        if not spec.get("internal"):
            result[name] = spec
    if not result or len(result) > 256:
        raise ValueError("Invalid catalog size")
    return result


def classify(suffix):
    if suffix in {"alerts", "notifications:status"}:
        return 0, "read-only"
    if suffix == "alerts:acknowledge" or suffix.startswith("notifications:"):
        return 4, "explicitly mutating"
    if suffix in {"doctor", "preflight", "help", "completion", "terminal:summary"}:
        return 1, "read-only"
    if suffix in {"", "maintenance:status", "inventory", "history", "p5:r02:status"}:
        return 0, "read-only" if suffix else "read-only until explicit Observe"
    if suffix in {"insights", "maintenance:preview", "maintenance:schedule:status", "maintenance:observe"}:
        return 2, "evidence-refreshing" if suffix == "maintenance:observe" else "read-only"
    if suffix.startswith(("p4:source:", "p4:browser:", "p4:cache:")):
        return 3, "explicitly mutating"
    if suffix.startswith(("p5:r03:", "p5:r04:")) and suffix.endswith((":status", ":proposal", ":reconcile", ":enroll", ":execute")):
        return 5, "read-only" if suffix.endswith((":status", ":proposal")) else "explicitly mutating"
    if suffix in {"explain", "plan", "policy:validate", "policy:evaluate", "policy:explain"}:
        return 4, "read-only"
    if suffix.startswith("maintenance:"):
        return 4, "evidence-refreshing" if suffix in {"maintenance:assisted", "maintenance:automatic"} else "explicitly mutating"
    return 6, "protected/native"


def reasons():
    source = p.load_json(p.CONTRACT / "p5-r03-recovery-status.schema.json")
    result = {}
    for code in source["$defs"]["r03_reason_code"]["enum"]:
        if re.fullmatch(r"P5_R03_[A-Z0-9_]{1,140}", code):
            words = code.removeprefix("P5_R03_").replace("_", " ").lower()
            result[code] = ("p5:r03:status", f"Recovery reports {words}. Inspect the exact slot before any settlement.")
    for field, code in (*p.REFERENCE_REASONS.items(), *p.SIGNAL_REASONS.items()):
        result[code] = ("policy:explain", "P2 protects this artifact when the " +
                        field.replace("_", " ") + " signal or reference applies.")
    for code, message in GUIDE.items():
        route = ("p5:r04:status" if "R04" in code else "p5:r03:status" if "RESERVATION" in code
                 else "history" if "UNRESOLVED_OPERATION" in code else
                 "maintenance:schedule:status" if "SYSTEMD" in code else
                 "maintenance:preview" if "ACCOUNTING" in code and code.startswith("P5") else "doctor")
        result[code] = (route, message)
    return result


def catalog(root, search, routes):
    needle = search.casefold().strip()
    if len(search) > 80 or not search.isprintable():
        raise ValueError("Invalid search")
    matches = {key: value for key, value in reasons().items() if needle and needle in key.casefold()}
    selected = {route for route, _ in matches.values()}
    registry = p.load_json(p.CONTRACT / "producer-registry.json")
    registered = sorted(pid for pid in p.validate_registry(registry)[0] if pid != "unknown")
    rows = []
    for name, spec in tasks(root).items():
        suffix = name[len(BASE):].lstrip(":")
        commands = " ".join(cmd for cmd in spec["cmds"] if isinstance(cmd, str))
        display = "--storage-task=" in commands
        category, effect = classify(suffix)
        description = safe(spec["desc"])
        ids = [pid for pid, target in routes.items() if target == suffix or suffix == "preflight"]
        if suffix.startswith(("alerts", "notifications:", "watch:")):
            ids = ["storage-watch"]
        if suffix in {"inventory", "explain", "policy:explain", "policy:evaluate"}:
            ids = registered
        if suffix not in selected and needle not in " ".join(
                [name, description, CATEGORIES[category], effect, *ids]).casefold():
            continue
        inputs = sorted(set(re.findall(r"\$\{?(POCKETLAB_[A-Z0-9_]+)", commands)))
        if suffix in INPUTS:
            inputs.append(INPUTS[suffix])
        extra = OPTIONS.get(suffix)
        if suffix == "completion":
            extra = "--shell zsh"
        if suffix == "preflight":
            extra = "Select one of " + ", ".join(sorted(ids))
        if suffix.endswith(":proposal") or suffix.endswith(("abandonment:status", "retained-incomplete:status")):
            extra = "--reservation ID"
        if ".CLI_ARGS" in commands and not display and not extra and not inputs:
            extra = "native CLI arguments"
        example = "task " + name
        if suffix in {"preflight", "completion", "alerts:acknowledge", "notifications:enable"}:
            example += " -- " + INPUTS[suffix]
        elif suffix in {"help", "insights"}:
            example += " -- " + extra
        elif suffix == "terminal:summary":
            example += ' < "$REPORT"'
        formats = ["rich", "text", "json"] if display else ["native"]
        if " --json" in commands or suffix.startswith("p5:r01:live:") and ".CLI_ARGS" in commands:
            formats = ["native", "json"]
        if suffix == "inventory":
            extra = "--manifest PATH, --namespace NAME, --measure"
        if suffix == "history":
            extra = "--cursor ID, --outcome interrupted"
        rows.append(dict(name=name, category=CATEGORIES[category], description=description,
                         scope="Local Dev/Test" if display else "Native task contract",
                         effect=effect, formats=formats, required_inputs=inputs,
                         optional_example=extra, producers=ids, example=example))
    rows.sort(key=lambda row: (CATEGORIES.index(row["category"]), row["name"]))
    return dict(tasks=rows, reasons={code: safe(message) for code, (_, message) in matches.items()},
                status="complete" if rows else "no_matches", execution_authorization=False)


def render(view, result):
    view.heading("Pocket Lab Lite | Storage tasks")
    view.line("Local Dev/Test | Search by name, category, producer or reason. No tasks are run.")
    for code, explanation in result["reasons"].items():
        view.line(code, "info")
        view.line(explanation)
    for category in CATEGORIES:
        rows = [row for row in result["tasks"] if row["category"] == category]
        if not rows:
            continue
        view.heading(category)
        for row in rows:
            view.line(row["example"], "info")
            view.line("  " + row["description"])
            view.line("  " + row["scope"] + " | " + row["effect"] + " | " + ", ".join(row["formats"]),
                      "secondary" if row["effect"] == "read-only" else "warn")
            for item in row["required_inputs"]:
                view.field("Input", item)
            if row["optional_example"]:
                view.field("Options", row["optional_example"])
    view.field("Matching commands", len(result["tasks"]))
    view.line("For completion, save --shell bash or --shell zsh output, inspect it and source it in that shell.")


def completion(root, shell):
    # Only literal, grammar-checked names can enter these templates.
    return completion_script(sorted(tasks(root)), shell)


def completion_script(names, shell):
    if not names or any(not re.fullmatch(r"lite:dev:(?:storage|assurance)(?::[a-z0-9-]+)*", n) for n in names):
        raise ValueError("Invalid completion name")
    words = "\n    ".join(names)
    if shell == "bash":
        script = '''# Review and source in Bash. This replaces task completion for the session.
_pocketlab_storage() {
  local part prefix word stem
  local -a names=(
    @NAMES@
  )
  COMPREPLY=()
  part="${COMP_LINE:0:COMP_POINT}"
  [[ "$part" =~ ^task[[:space:]]+([a-z0-9:-]*)$ ]] || return 0
  prefix="${BASH_REMATCH[1]}"
  stem=""
  if [[ "$COMP_WORDBREAKS" == *:* && "$prefix" == *:* ]]; then
    stem="${prefix%:*}:"
  fi
  for word in "${names[@]}"; do
    if [[ "$word" == "$prefix"* ]]; then
      COMPREPLY+=("${word#"$stem"}")
    fi
  done
  return 0
}
complete -F _pocketlab_storage task'''
    elif shell == "zsh":
        script = '''# After compinit, review and source in Zsh. Replaces task completion for this session.
_pocketlab_storage() {
  local -a names
  names=(
    @NAMES@
  )
  (( CURRENT == 2 )) || return 1
  compadd -a names
}
compdef _pocketlab_storage task'''
    else:
        raise ValueError("Unknown shell")
    return dict(shell=shell, script=script.replace("@NAMES@", words) + "\n",
                status="complete", execution_authorization=False)
