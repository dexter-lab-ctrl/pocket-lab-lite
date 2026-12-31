"""Static storage handbook inputs. No runtime imports or shell evaluation."""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path, PurePosixPath

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parents[3]
MODEL = "architecture/metadata/development-storage.yml"
SCHEMA = "contracts/metadata/development-storage.schema.json"
CONTRACT = "contracts/dev-storage/"
DEV = "scripts/dev/lite/"
BASE = "lite:dev:storage"
HOST = "lite:dev:qualification"
GIT = "https://github.com/dexter-lab-ctrl/pocket-lab-lite"
UNSAFE = re.compile(
    r"(?i)(?:/(?:home|Users|mnt|root|private|var/lib)/|[a-z]:[\\/](?:users|windows)\\|"
    r"-----BEGIN |(?:password|secret|access[_-]?key|bearer|token)(?:[ \t]*[:=][ \t]*|[ \t]+)[\w./+-]{6,}|"
    r"github_pat_|gh[pousr]_[\w]{10,}|AKIA[A-Z0-9]{16}|[\w.+-]+@[\w.-]+\.[a-z]{2,}|"
    r"<(?:script|iframe|object)\b|javascript:|!\[[^]]*\]\(https?://)"
)


def clean(value):
    if UNSAFE.search(value) or "\0" in value:
        raise ValueError("Private or active content in storage projection")
    return value


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate input key")
    return result


class Metadata(yaml.SafeLoader):
    """Same duplicate and alias policy as storage_catalog.tasks."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError("Alias in metadata")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        return unique(self.construct_pairs(node, deep=deep))


class Sources:
    def __init__(self, tracked, root=ROOT):
        self.root = root
        self.tracked = frozenset(tracked)
        self.digests = {}
        self.trees = {}

    def path(self, name):
        rel = PurePosixPath(name)
        if (name not in self.tracked or rel.is_absolute() or ".." in rel.parts
                or str(rel) != name or "\\" in name or not name.startswith((
                    "Taskfile.yml", "tasks/", DEV, "scripts/docs/", "scripts/dev/",
                    "tests/", ".github/workflows/", CONTRACT, "contracts/assurance/", "security/assurance/", "contracts/metadata/", "architecture/metadata/", "architecture/icons/",
                    "docs/development/", "mkdocs.yml", ".vscode/", "playwright."))):
            raise ValueError(f"Untracked or out of scope: {name}")
        path = self.root
        for part in rel.parts:
            path = path / part
            if path.is_symlink():
                raise ValueError("Symbolic source")
        if not path.is_file() or path.stat().st_size > 2_000_000:
            raise ValueError(f"Unavailable or oversized input: {name}")
        return path

    def read(self, name):
        raw = self.path(name).read_bytes()
        self.digests[name] = hashlib.sha256(raw).hexdigest()
        return raw.decode("utf-8")

    def yaml(self, name):
        return yaml.load(self.read(name), Loader=Metadata)

    def json(self, name):
        return json.loads(self.read(name), object_pairs_hook=unique)

    def tree(self, name):
        if name not in self.trees:
            self.trees[name] = ast.parse(self.read(name), filename=name)
        return self.trees[name]

    def literal(self, name, key):
        for node in self.tree(name).body:
            if isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == key for t in node.targets):
                return ast.literal_eval(node.value)
        raise ValueError(f"Missing static declaration {name} {key}")

    def reference(self, ref):
        module, _, symbol = ref.partition(".")
        path = DEV + module + ".py"
        symbols = {n.name for n in ast.walk(self.tree(path))
                   if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
        if symbol and symbol not in symbols:
            raise ValueError("Unknown diagram source " + ref)
        return path

    def reviewed(self, review):
        changed = []
        for path, identity in review.items():
            data = self.read(path).encode()
            blob = b"blob %d\0" % len(data) + data
            if hashlib.sha1(blob, usedforsecurity=False).hexdigest() != identity:
                changed.append(path)
        return changed


def exact(name):
    return name == BASE or name.startswith(BASE + ":")


def taskfiles(src):
    """Read only reachable includes. Keep all aliases and internal dependencies."""
    rows, owners = {}, {}

    def visit(path, prefix="", inherited=False, stack=()):
        if path in stack or len(stack) > 12:
            raise ValueError("Recursive Task include")
        raw = src.yaml(path)
        for key, inc in raw.get("includes", {}).items():
            item = {"taskfile": inc} if isinstance(inc, str) else inc
            if item.get("aliases") or item.get("excludes"):
                raise ValueError("Review include naming rules before projection")
            target = str(PurePosixPath(path).parent / item["taskfile"])
            if not re.fullmatch(r"tasks/[\w./-]+\.ya?ml", target):
                raise ValueError("Unexpected Task source")
            visit(target, prefix if item.get("flatten") else prefix + key + ":",
                  inherited or item.get("internal", False), (*stack, path))
        for key, spec in raw["tasks"].items():
            name = prefix + key
            if not isinstance(spec, dict):
                spec = {"cmds": spec if isinstance(spec, list) else [spec]}
            if (not isinstance(spec.get("aliases", []), list)
                    or any(not isinstance(x, str) or not re.fullmatch(r"[\w:.-]+", x)
                           for x in spec.get("aliases", []))
                    or type(spec.get("internal", False)) is not bool):
                raise ValueError("Malformed task metadata")
            aliases = [prefix + x for x in spec.get("aliases", [])]
            for label in [name, *aliases]:
                if label in owners:
                    raise ValueError("Ambiguous task " + label)
                owners[label] = name
            deps, commands = [], []
            for dep in spec.get("deps", []):
                deps.append(dep if isinstance(dep, str) else dep["task"])
            for cmd in spec.get("cmds", []):
                if isinstance(cmd, dict) and "task" in cmd:
                    deps.append(cmd["task"])
                elif isinstance(cmd, str):
                    commands.append(cmd)
                elif isinstance(cmd, dict) and "cmd" in cmd:
                    commands.append(cmd["cmd"])
                else:
                    commands.append("<structured>")
            if spec.get("cmd"):
                commands.append(spec["cmd"])
            rows[name] = dict(name=name, source=path, spec=spec, commands=commands,
                              aliases=aliases, internal=bool(inherited or spec.get("internal")),
                              deps=[x[1:] if x.startswith(":") else prefix + x for x in deps])
    visit("Taskfile.yml")
    for row in rows.values():
        row["deps"] = sorted({owners.get(d, d) for d in row["deps"]})
    return rows


def selected(rows):
    names = {n for n, t in rows.items() if exact(n) or any(map(exact, t["aliases"]))
             or n.startswith(HOST + ":") or n in {"lite:test:docs", "lite:release:dry-run"}}
    todo = list(names)
    while todo:
        for target in rows[todo.pop()]["deps"]:
            if target not in rows:
                raise ValueError("Missing adjacent task " + target)
            if target not in names:
                names.add(target)
                todo.append(target)
    resolved = set()
    def order(name, stack):
        if name in stack:
            raise ValueError("Circular task dependency")
        if name not in resolved:
            for dep in rows[name]["deps"]:
                order(dep, (*stack, name))
            resolved.add(name)
    for name in names:
        order(name, ())
    return {n: rows[n] for n in sorted(names)}


def validate_model(src, model):
    schema = src.json(SCHEMA)
    jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(model)
    clean(json.dumps(model))
    if not {"Taskfile.yml", "contracts/dev-storage/policy.json", "contracts/dev-storage/p5-maintenance.json",
            DEV + "storage_terminal.py", DEV + "storage_productivity.py", DEV + "storage_watch_cli.py"} <= model["review"].keys():
        raise ValueError("Missing mandatory authority review")
    components = model["components"]
    icons = {v["id"]: v for v in src.json("architecture/metadata/icon-sources.json")["icons"]}
    src.read("architecture/metadata/icon-licenses.json")
    for _, icon, _, _, path in components.values():
        src.read(path)
        if icon not in icons:
            raise ValueError("Missing diagram icon " + icon)
        source = icons[icon]["local_path"]
        src.read(source)
        if src.digests[source] != icons[icon]["sha256"]:
            raise ValueError("Icon pin mismatch " + icon)
    maps, flows = model["maps"], model["flows"]
    if (set(maps) & set(flows) or not {"context", "components", "topology", "authority", "zones"} <= maps.keys()
            or not set("execution decision transaction observe coverage peak interruption shared timer routes delivery".split()) <= flows.keys()):
        raise ValueError("Missing or duplicate diagram")
    for key, view in {**maps, **flows}.items():
        flow = key in flows
        if flow:
            if view["owner"] not in components or "edges" in view:
                raise ValueError("Invalid owner")
            for ref in view["refs"]:
                src.reference(ref)
        elif "steps" in view:
            raise ValueError("Unexpected map type")
        nodes = set()
        for a, label, b in view["steps" if flow else "edges"]:
            if (a == b or not re.fullmatch(r"[\w -]+", label) or
                    (flow and not all(re.fullmatch("[A-Z][A-Za-z0-9]*", x) for x in (a, b))) or
                    (not flow and not {a, b} <= components.keys())):
                raise ValueError("Invalid diagram edge in " + key)
            nodes.update([a, b])
        reached = {view["steps" if flow else "edges"][0][0]}
        for _ in nodes:
            for a, _, b in view["steps" if flow else "edges"]:
                if a in reached or (not flow and b in reached):
                    reached.update((a, b))
        if reached != nodes:
            raise ValueError("Disconnected view " + key)
    assigned = {cid for view in maps.values() for a, _, b in view["edges"] for cid in (a, b)}
    if assigned != set(components):
        raise ValueError("Component missing from architecture")
    records = model["evidence"]
    prs = [item[0] for item in records]
    if prs != sorted(set(prs)) or not set(range(664, 681)) <= set(prs):
        raise ValueError("Missing or duplicate milestone")
    for pr, date, merge, source, tree, topic, owner, status, claim, limit, comment in records:
        if (owner not in components or len(limit) < 10 or
                re.search(r"(?i)production.ready|unconditionally|all platforms|fully qualified|operationally enabled", claim)
                or (pr == 669 and status != "partial") or (pr == 680 and "unconfirmed" not in limit)):
            raise ValueError("Unsupported assurance claim")
    return model
