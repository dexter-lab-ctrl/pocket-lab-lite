"""Project tracked inputs into the existing development portal, offline."""
from __future__ import annotations

import hashlib
import jsonschema
import json
from pathlib import Path
import re
import sys
import tempfile

DOCS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(DOCS), str(DOCS / "graphviz")]

from architecture_model import fingerprint
from storage.commands import PAGES, anchor, inventory
from storage.source import MODEL, ROOT, Sources, clean, exact, validate_model
from storage.views import (
    ART, DOC, GUIDE, OVERVIEW, architecture, configuration, data, diagram_assets,
    evidence, producers, reason_index, reason_page, references, samples, preflight_states,
)

GENERATOR = "scripts/docs/storage/generate.py"
MANIFEST = "contracts/generated/development-storage/manifest.json"
TITLES = {**PAGES, **{key: v[0] for key, v in OVERVIEW.items()},
          "configuration": "Storage configuration and schemas",
          "evidence": "Development storage qualification and assurance",
          "reasons": "Development storage reason codes"}
OUTPUT_LIMIT = 8_000_000


def stable(payload):
    return json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def verify_links(src, outputs, tasks):
    authored = {path: src.read(path) for path in src.tracked
                if path.startswith("docs/development/storage/") and path.endswith(".md")}
    nav = src.read("mkdocs.yml")
    projected = {path for path in outputs if path.endswith(".md")}
    declared = {"docs/" + item for item in re.findall(
        r": ((?:generated/)?development/storage/[\w-]+\.md)\s*$", nav, re.M)}
    if declared != projected | set(authored):
        raise ValueError("Storage navigation does not match page ownership")
    for name, task in tasks.items():
        page = outputs[DOC + task["page"] + ".md"]
        if page.count("{#" + anchor(name) + "}") != 1:
            raise ValueError("Broken task anchor " + name)
    import posixpath
    pages = {**authored, **{k: v for k, v in outputs.items() if k.endswith(".md")}}
    for path, body in pages.items():
        clean(body)
        if nav.count(": " + path[5:] + "\n") != 1:
            raise ValueError("Expected exactly one canonical nav entry " + path)
        for url in re.findall(r"\]\(([^) ]+)\)", body):
            if "/blob/main/contracts/dev-storage/" in url:
                src.path(url.split("/blob/main/")[1].split("#")[0])
            if url.startswith("https://"):
                continue
            base, _, fragment = url.partition("#")
            target = posixpath.normpath(posixpath.join(posixpath.dirname(path), base)) if base else path
            if target not in outputs and target not in src.tracked:
                raise ValueError(f"Broken reference {path}: {url}")
            if fragment and target.startswith(DOC) and "{#" + fragment + "}" not in outputs[target]:
                raise ValueError("Broken storage anchor " + url)
            if fragment and target in authored:
                headings = re.findall(r"^#+ (.+)$", authored[target], re.M)
                slugs = {re.sub(r"[- ]+", "-", re.sub(r"[^\w -]", "", h.lower())) for h in headings}
                if fragment not in slugs and "{#" + fragment + "}" not in authored[target]:
                    raise ValueError("Broken handbook anchor " + url)
        check_examples(body, tasks)
    legacy = "docs/development/developer-storage-lifecycle.md"
    if legacy not in src.tracked or legacy[5:] not in nav:
        raise ValueError("Historical route lost")


def check_examples(body, tasks):
    """Examples in executable fences are restricted to known inspection routes."""
    import shlex
    for block in re.findall(r"^ *```(?:bash|sh|shell)\b[^\n]*\n(.*?)^ *```", body, re.S | re.M):
        for line in block.strip().splitlines():
            if not line.strip() or line.strip().startswith("#"):
                continue
            words = shlex.split(line)
            if (any(c in line for c in ";&|`$<>()") or len(words) < 2 or words[0] != "task"
                    or words[1] not in tasks or tasks[words[1]]["effect"] not in {"read", "console"}
                    or tasks[words[1]]["internal"] or tasks[words[1]]["inputs"]
                    or len(words) == 3 or (len(words) > 2 and words[2] != "--")):
                raise ValueError("Unsafe beginner example")
            opts = tasks[words[1]]["options"]
            args = iter(words[3:])
            seen = set()
            for token in args:
                flag = token.removeprefix("--")
                if not token.startswith("--") or flag not in opts or (flag in seen and not opts[flag]["repeat"]):
                    raise ValueError("Unsupported example option")
                seen.add(flag)
                spec = opts[flag]
                if spec["kind"] != "flag":
                    val = next(args, None)
                    if not val or val.startswith("--"):
                        raise ValueError("Missing example argument")
                    if flag == "search" and (len(val) > 80 or not val.isprintable()):
                        raise ValueError("Invalid search example")
                    choices = [str(x) for x in spec["choices"]]
                    if spec["kind"] == "int":
                        number = int(val)
                        if choices and ".." in choices[0]:
                            lo, hi = map(int, choices[0].split(".."))
                            if not lo <= number <= hi:
                                raise ValueError("Out of range example")
                            continue
                    if choices and val not in choices:
                        raise ValueError("Unsupported example value")
            if {"format", "json"} <= seen or any(o["required"] and k not in seen for k, o in opts.items()):
                raise ValueError("Inconsistent example options")


def reconcile_catalog(src, tasks):
    """Compare the public help declarations and IDE shortcuts without importing their owners."""
    from storage.source import BASE, DEV
    catalog = DEV + "storage_catalog.py"
    for field in ("INPUTS", "OPTIONS"):
        for suffix, example in src.literal(catalog, field).items():
            name = BASE + ":" + suffix
            row = tasks.get(name)
            flags = set(re.findall(r"--([a-z0-9-]+)", example))
            if not row or row["internal"] or not flags <= row["options"].keys():
                raise ValueError("Stale terminal catalog " + name)
    editor = src.json(".vscode/tasks.json")
    choices, = [i["options"] for i in editor["inputs"] if i["id"] == "storageProducer"]
    if sorted(choices) != tasks[BASE + ":preflight"]["options"]["producer"]["choices"]:
        raise ValueError("IDE preflight drift")
    for shortcut in editor["tasks"]:
        args = shortcut.get("args", [])
        if not args or not exact(args[0]):
            continue
        name = args[0]
        if (shortcut.get("command") != "task" or shortcut.get("type") != "process"
                or name not in tasks or tasks[name]["internal"] or "editor" in tasks[name]):
            raise ValueError("Invalid IDE task " + name)
        row = tasks[name]
        if row["effect"] == "read":
            for choice in choices:
                example = " ".join(args).replace("$" + "{input:storageProducer}", choice)
                check_examples("```bash\ntask " + example + "\n```", tasks)
        elif name != BASE + ":maintenance:observe" or len(args) != 1 or row["effect"] != "refresh":
            raise ValueError("Unreviewed IDE effect " + name)
        row["editor"] = clean(shortcut["label"])


def build(src, *, strict, render=diagram_assets):
    model = validate_model(src, src.yaml(MODEL))
    changed = src.reviewed(model["review"])
    if strict and changed:
        raise ValueError("Manual review required for " + ", ".join(changed))
    for path in (GENERATOR, "scripts/docs/storage/views.py", "scripts/docs/storage/commands.py",
                 "scripts/docs/storage/source.py", "scripts/docs/graphviz/graphviz_renderer.py",
                 "scripts/docs/graphviz/architecture_model.py", "scripts/docs/graphviz/architecture_pages.py",
                 "scripts/docs/graphviz/svg_icon_embedder.py", "scripts/docs/graphviz/icon_registry.py",
                 ".vscode/tasks.json"):
        src.read(path)
    tasks = inventory(src, strict)
    for item in tasks.values():
        if strict and item["effect"] == "unknown":
            raise ValueError("Classification missing")
        if item["owner"] not in model["components"]:
            raise ValueError("Unknown component")
        src.read("docs/development/storage/" + item["guide"] + ".md")
    reconcile_catalog(src, tasks)
    parts, outputs = architecture(src, model, render)
    parts["data"].extend(data(src))
    parts["producers"].extend(producers(src))
    parts["configuration"].extend(configuration(src))
    parts["evidence"].extend(evidence(model))
    reasons = reason_index(src)
    parts["reasons"].extend(reason_page(reasons, tasks))
    for page, text in references(tasks, reasons, samples(src), preflight_states(src)):
        parts[page].append(text)
    if set(parts) != TITLES.keys():
        raise ValueError("Unexpected storage page set")
    schema = src.json("contracts/metadata/development-storage-output.schema.json")
    for path in sorted(src.tracked):
        if path.startswith("docs/development/storage/") and path.endswith(".md"):
            src.read(path)
    src.read("mkdocs.yml")
    source_id = fingerprint(src.digests)
    for key, title in TITLES.items():
        intro = OVERVIEW[key][1] if key in OVERVIEW else "Source-derived reference for the local development checkout."
        warning = '!!! warning "Input review pending"\n    Do not rely on these projections.\n\n' if changed else ""
        page = (f"---\ntitle: {json.dumps(title)}\ndescription: {json.dumps(intro)}\ngenerated: true\n"
                f"audience: development\npage_type: reference\nconfidence: source-derived\ngenerator: {GENERATOR}\n"
                f"schema_revision: 1\nsource_fingerprint: {source_id}\nvalidation_status: generated\n"
                f"---\n\n# {title}\n\n[Development Storage Framework]({GUIDE}index.md) · "
                f"[Assurance](evidence.md) · [Command index](everyday.md)\n\n{warning}{intro}\n\n"
                + "\n\n".join(parts[key]))
        outputs[DOC + key + ".md"] = "\n".join(s.rstrip() for s in page.splitlines()).rstrip() + "\n"
    verify_links(src, outputs, tasks)
    task_map = {name: dict(page=row["page"], anchor=anchor(name), effect=row["effect"],
                          owner=row["owner"], internal=row["internal"], aliases=row["aliases"],
                          dependencies=row["deps"], source=row["source"])
                for name, row in tasks.items()}
    manifest = dict(schema_version=1, generator=GENERATOR, source_fingerprint=fingerprint(src.digests),
                    inputs=src.digests, pending_review=changed, tasks=task_map,
                    storage_count=sum(map(exact, tasks)), reasons=len(reasons),
                    outputs={path: sha(value) for path, value in outputs.items()})
    if source_id != manifest["source_fingerprint"]:
        raise ValueError("Late handbook input")
    jsonschema.Draft202012Validator(schema).validate(manifest)
    outputs[MANIFEST] = stable(manifest)
    for text in outputs.values():
        clean(text)
    bounded(outputs)
    return outputs


def bounded(outputs):
    if sum(len(s.encode("utf-8")) for s in outputs.values()) > OUTPUT_LIMIT:
        raise ValueError("Storage projection exceeds its own budget")


def publish(root, outputs, check, *, assurance=False):
    """Keep the two projection domains disjoint. No automatic deletion."""
    expected = set(outputs)
    doc, art, contract = (("docs/generated/development/assurance/", "docs/assets/development-assurance/",
                           "contracts/generated/assurance/") if assurance else
                          (DOC, ART, "contracts/generated/development-storage/"))
    manifest = contract + "manifest.json"
    for name in sorted(expected):
        if (not (name.startswith((doc, art)) or name == manifest)
                or ".." in Path(name).parts or Path(name).is_absolute()):
            raise ValueError("Unowned projection")
    for prefix in (doc, art, contract):
        folder = root / prefix
        if any(p.is_symlink() for p in (folder, *folder.parents)):
            raise ValueError("Unsafe output path")
        for entry in folder.rglob("*"):
            if entry.is_symlink() or (not entry.is_dir() and str(entry.relative_to(root)) not in expected):
                raise ValueError("Orphan or unsafe storage output " + str(entry.relative_to(root)))
    for name, text in outputs.items():
        target = root / name
        if target.is_symlink() or (target.exists() and (not target.is_file() or target.stat().st_nlink != 1)):
            raise ValueError("Unsafe projection target")
        if check:
            if not target.is_file() or target.read_bytes() != text.encode():
                raise ValueError("Stale or missing projection " + name)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as temp:
                temp.write(text.encode())
            path = Path(temp.name)
            path.chmod(0o644)
            path.replace(target)


def main():
    if sys.argv[1:] not in (["generate"], ["check"]):
        raise SystemExit("Expected generate or check with NUL-separated tracked paths on stdin")
    raw = sys.stdin.buffer.read(4_000_001)
    if len(raw) > 4_000_000 or not raw.endswith(b"\0"):
        raise ValueError("Missing or oversized tracked inventory")
    src = Sources(raw[:-1].decode().split("\0"))
    check = sys.argv[1] == "check"
    outputs = build(src, strict=check)
    publish(ROOT, outputs, check)
    print("Storage handbook", sys.argv[1], len(outputs), "owned files")


if __name__ == "__main__":
    main()
