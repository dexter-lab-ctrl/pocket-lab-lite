#!/usr/bin/env python3
"""Read-only engineering audit of tracked R01-001-A source evidence.

No repository modules are imported. No producer, validation workload, trust
service, runtime database or storage operation is invoked. This is a future
consistency gate, not a semantic call-graph proof or runtime authority.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from functools import lru_cache
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
AUDIT = "contracts/dev-storage/audit/r01-001-a/"
LEDGER = AUDIT + "ledger.json"
CLOSED = frozenset({"source_reconciled", "reconciled_with_finding",
                    "source_boundary_external", "excluded_with_evidence"})
STATUSES = CLOSED | {"pending", "in_review", "missing_contract_target",
                     "unresolved_dynamic_edge"}
PACKAGES = frozenset("R01-001-" + x for x in "ABCDEFQ")
GATES = {f"A-G{i:02d}" for i in range(1, 31)}
GRAPH_KEYS = ("source_seams_file", "producer_paths_file",
              "component_package_paths_file", "release_cache_protection_file",
              "admission_paths_file")
REGISTRY = "contracts/dev-storage/producer-registry.json"
INVENTORY = "scripts/dev/lite/dev_storage_inventory.py"
PROFILES = "scripts/dev/lite/dev_storage_profiles.py"


class CensusError(ValueError):
    pass


def safe_path(path):
    if not isinstance(path, str) or not path or "\\" in path:
        raise CensusError("noncanonical repository path")
    p = PurePosixPath(path)
    if path == "." or p.is_absolute() or p.as_posix() != path or any(x in (".", "..", ".git") for x in p.parts):
        raise CensusError("noncanonical repository path")
    if any(ord(c) < 32 for c in path):
        raise CensusError("control in repository path")
    return path


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise CensusError("duplicate JSON member: " + key)
        result[key] = value
    return result


def decode_json(raw):
    return json.loads(raw, object_pairs_hook=object_pairs)


class Git:
    """Only immutable tracked objects are read, never live artifact paths."""

    def __init__(self, root):
        self.root = root

    def run(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args], check=True,
            env={**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                 "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1"},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45,
        ).stdout

    def resolve(self, ref):
        value = self.run("rev-parse", "--verify", "--end-of-options",
                         ref + "^{commit}").decode("ascii").strip()
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
            raise CensusError("invalid commit identity")
        return value

    @lru_cache(maxsize=8)
    def tree(self, commit):
        raw = self.run("ls-tree", "-r", "-z", "--full-tree", commit)
        entries = {}
        for row in raw.split(b"\0"):
            if not row:
                continue
            identity, name = row.split(b"\t", 1)
            mode, kind, sha = identity.decode("ascii").split()
            path = safe_path(name.decode("utf-8"))
            entries[path] = (mode, kind, sha)
        return entries

    def blob(self, commit, path):
        path = safe_path(path)
        value = self.tree(commit).get(path)
        if not value or value[1] != "blob" or value[0] not in ("100644", "100755"):
            raise CensusError("missing/nonregular tracked source: " + path)
        return value[2]

    @lru_cache(maxsize=512)
    def text(self, commit, path):
        return self.run("cat-file", "blob", self.blob(commit, path)).decode("utf-8")

    def json(self, commit, path):
        return decode_json(self.text(commit, path))


def unique(rows, key, name, errors):
    result = {}
    for row in rows:
        identity = key(row)
        if identity in result:
            errors.append("duplicate " + name + ": " + str(identity))
        result[identity] = row
    return result


def reconcile_set(expected, observed, name, errors):
    for item in sorted(expected - observed):
        errors.append("missing " + name + ": " + str(item))
    for item in sorted(observed - expected):
        errors.append("stale " + name + ": " + str(item))


def assignment(module, name):
    values = []
    for node in module.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == name for t in node.targets):
            values.append(node.value)
    if len(values) != 1:
        raise CensusError("missing/ambiguous static declaration: " + name)
    return values[0]


def selector_lines(source):
    table = assignment(ast.parse(source), "NAMESPACES")
    if not isinstance(table, ast.Dict) or any(k is None for k in table.keys):
        raise CensusError("inventory dispatch changed; review required")
    pairs = [(ast.literal_eval(k), k.lineno) for k in table.keys]
    if any(not isinstance(k, str) for k, _ in pairs) or len(dict(pairs)) != len(pairs):
        raise CensusError("invalid inventory selector declarations")
    return dict(pairs)


def profile_pairs(source):
    """Extract declared tuples, not runtime permission or classification."""
    mod = ast.parse(source)

    def literal(name):
        return ast.literal_eval(assignment(mod, name))

    summary = assignment(mod, "SUMMARY_PRODUCERS")
    if (not isinstance(summary, ast.Call) or not isinstance(summary.func, ast.Name)
            or summary.func.id != "frozenset" or len(summary.args) != 1
            or summary.keywords):
        raise CensusError("summary producer declaration changed; review required")
    summaries = ast.literal_eval(summary.args[0])
    components = literal("COMPONENTS")
    real = assignment(mod, "REAL_PRODUCERS")
    if (not isinstance(real, ast.BinOp) or not isinstance(real.op, ast.BitOr)
            or not isinstance(real.right, ast.Set)):
        raise CensusError("real producer declaration changed; review required")
    additional = ast.literal_eval(real.right)
    if additional != {"source-packaging", "developer-tool-cache"}:
        raise CensusError("additional real producer declarations changed; review required")
    classes = [n for n in mod.body if isinstance(n, ast.FunctionDef) and n.name == "classes_for"]
    if len(classes) != 1:
        raise CensusError("classes_for declaration changed; review required")
    summary_classes = []
    for node in classes[0].body:
        if (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                and len(node.test.comparators) == 1
                and isinstance(node.test.comparators[0], ast.Name)
                and node.test.comparators[0].id == "SUMMARY_PRODUCERS"
                and len(node.body) == 1 and isinstance(node.body[0], ast.Return)):
            summary_classes.append(ast.literal_eval(node.body[0].value))
    if summary_classes != [{"deterministic-completion-summary", "sanitized-test-report-tree"}]:
        raise CensusError("summary class dispatch changed; review required")
    small, tree = literal("SMALL"), literal("TREE")
    pairs = {(pid, cls, tree if cls == "sanitized-test-report-tree" else small)
             for pid in summaries for cls in summary_classes[0]}
    pairs |= {(pid, row[0], small) for pid, row in components.items()}
    pairs |= {("source-packaging", literal("PACKAGE_CLASS"), literal("PACKAGE")),
              ("developer-tool-cache", literal("CACHE_CLASS"), literal("CACHE"))}
    return pairs, {tree, literal("COMPRESSED")}


def metadata(source, path):
    """Future deterministic Python AST discovery; calls are candidates only."""
    safe_path(path)
    mod = ast.parse(source, filename=path)
    symbols, calls, imports = [], [], []

    class Walker(ast.NodeVisitor):
        def __init__(self):
            self.scope = []

        def definition(self, node):
            self.scope.append(node.name)
            name = ".".join(self.scope)
            start = min([node.lineno, *[d.lineno for d in node.decorator_list]])
            symbols.append({"id": f"{path}:{node.lineno}:{name}", "name": name,
                            "start": start, "end": node.end_lineno,
                            "status": "pending"})
            self.generic_visit(node)
            self.scope.pop()

        visit_FunctionDef = definition
        visit_AsyncFunctionDef = definition
        visit_ClassDef = definition

        def visit_Call(self, node):
            target = ast.unparse(node.func)
            calls.append({"scope": ".".join(self.scope) or "<module>",
                          "start": node.lineno, "end": node.end_lineno,
                          "target": target, "status": "pending"})
            self.generic_visit(node)

        def visit_Import(self, node):
            imports.append({"start": node.lineno, "end": node.end_lineno,
                            "module": None,
                            "names": [[n.name, n.asname] for n in node.names]})

        def visit_ImportFrom(self, node):
            imports.append({"start": node.lineno, "end": node.end_lineno,
                            "module": "." * node.level + (node.module or ""),
                            "names": [[n.name, n.asname] for n in node.names]})

    Walker().visit(mod)
    return {"path": path, "line_count": len(source.splitlines()),
            "symbols": sorted(symbols, key=lambda r: (r["start"], r["id"])),
            "imports": sorted(imports, key=lambda r: (r["start"], r["end"])),
            "call_candidates": sorted(calls, key=lambda r: (r["start"], r["end"], r["target"])),
            "limitations": "Syntax-only discovery; no execution or resolved dispatch."}


def ranges_cover(ranges, lines):
    next_line = 1
    for start, end in sorted(ranges):
        if type(start) is not int or type(end) is not int or start < 1 or end < start or end > lines:
            return False
        if start > next_line:
            return False
        next_line = max(next_line, end + 1)
    return next_line == lines + 1


def check_status(row, identity, errors, pending):
    status = row.get("status")
    if status not in STATUSES:
        errors.append("invalid disposition: " + identity)
        return
    if status not in CLOSED:
        pending.append(identity)
    if status == "excluded_with_evidence" and not row.get("exclusion_reason"):
        errors.append("unjustified exclusion: " + identity)
    if status == "source_boundary_external" and not all(
            row.get(k) for k in ("invocation", "inputs", "outputs", "assumptions", "failure")):
        errors.append("incomplete external interface: " + identity)


def baseline_candidates(tree, declared):
    """Minimum structural roots; not an exhaustive source universe."""
    return set(declared) | {
        path for path, (mode, kind, _) in tree.items()
        if kind == "blob" and mode in ("100644", "100755") and not path.startswith(AUDIT)
        and (path.startswith(("contracts/dev-storage/", "scripts/dev/lite/dev_storage_",
                              "tests/dev/", ".github/workflows/", ".github/actions/",
                              "docs/development/developer-storage", "tasks/Taskfile"))
             or path in {"Taskfile.yml", "package.json"}
             or (path.startswith("playwright") and path.endswith(".config.ts")))
    }


def reconcile(git, head):
    errors, pending = [], []
    ledger = git.json(head, LEDGER)
    if ledger.get("schema_version") != "pocketlab-lite.r01-001-a-ledger/v1":
        raise CensusError("unsupported census ledger")
    baseline = ledger["baseline"]["commit"]
    if git.resolve(baseline) != baseline:
        raise CensusError("baseline commit changed")
    if git.run("rev-parse", baseline + "^{tree}").decode("ascii").strip() != ledger["baseline"]["tree"]:
        errors.append("baseline tree mismatch")
    registry = git.json(baseline, REGISTRY)
    current_registry = git.json(head, REGISTRY)
    if current_registry != registry:
        errors.append("registry changed: refresh source evidence")
    expected = unique(registry["producers"], lambda x: x["producer_id"], "registry producer", errors)
    producers = unique(ledger["producers"], lambda x: x["id"], "census producer", errors)
    reconcile_set(set(expected), set(producers), "producer", errors)
    files = unique(ledger["files"], lambda x: x["path"], "file", errors)
    declared, relationships = set(), 0
    for pid, original in sorted(expected.items()):
        declared.update(original["source_contract"])
        relationships += len(original["source_contract"])
        if pid not in producers:
            continue
        row = producers[pid]
        check_status(row, "producer:" + pid, errors, pending)
        reconcile_set(set(original["namespaces"]), set(row["namespaces"]), "namespace:" + pid, errors)
        reconcile_set(set(original["artifact_types"]), set(row["artifact_types"]), "artifact type:" + pid, errors)
        rels = unique(row["source_contract"], lambda x: x["path"], "source relationship:" + pid, errors)
        reconcile_set(set(original["source_contract"]), set(rels), "source relationship:" + pid, errors)
        for path, relation in sorted(rels.items()):
            check_status(relation, pid + ":" + path, errors, pending)
            if path not in files or relation.get("blob") != files[path].get("blob"):
                errors.append("missing/mismatched source relationship target: " + pid + ":" + path)
    for path in sorted(baseline_candidates(git.tree(baseline), declared) - set(files)):
        errors.append("missing minimum discovery candidate: " + path)
    for path in sorted(baseline_candidates(git.tree(head), declared) - set(files)):
        if path not in ledger.get("audit_tool_paths", []):
            errors.append("new minimum discovery candidate: " + path)
    changes = unique(ledger.get("publication_changes", []), lambda x: x["path"], "publication change", errors)
    line_counts = {}
    for path, row in sorted(files.items()):
        check_status(row, "file:" + path, errors, pending)
        if git.blob(baseline, path) != row["blob"]:
            errors.append("stale baseline source blob: " + path)
        current = git.blob(head, path)
        if current != row["blob"]:
            change = changes.get(path)
            if (not change or change.get("baseline_blob") != row["blob"]
                    or change.get("publication_blob") != current
                    or not change.get("reason")):
                errors.append("stale current source evidence: " + path)
            else:
                # Allowed append-only engineering evidence changes still need
                # an exact identity, preserved old bytes and future review.
                old, new = git.text(baseline, path), git.text(head, path)
                if not new.startswith(old):
                    errors.append("non-append publication change: " + path)
                if change.get("status") not in CLOSED:
                    pending.append("publication review:" + path)
        if row.get("reviewed_ranges") or row.get("status") in CLOSED:
            lines = len(git.text(baseline, path).splitlines())
            line_counts[path] = lines
            for start, end in row.get("reviewed_ranges", []):
                if not 1 <= start <= end <= lines:
                    errors.append("invalid source range: " + path)
            if row.get("status") in CLOSED and not ranges_cover(row.get("reviewed_ranges", []), lines):
                errors.append("closed file without full reviewed ranges: " + path)

    def evidence(row, name):
        path = row.get("path")
        commit = row.get("commit", baseline)
        if path not in files or commit != baseline or row.get("blob") != files[path]["blob"]:
            errors.append("unbound source evidence: " + name)
            return
        if path not in line_counts:
            line_counts[path] = len(git.text(baseline, path).splitlines())
        start, end = row.get("start"), row.get("end")
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= line_counts[path]:
            errors.append("missing/invalid line evidence: " + name)

    selectors = unique(ledger["selectors"], lambda x: x["id"], "selector", errors)
    actual_selectors = selector_lines(git.text(baseline, INVENTORY))
    reconcile_set(set(actual_selectors), set(selectors), "inventory selector", errors)
    for key, row in sorted(selectors.items()):
        check_status(row, "selector:" + key, errors, pending)
        if actual_selectors.get(key) != row.get("line"):
            errors.append("stale selector source line: " + key)
    pairs, synthetic = profile_pairs(git.text(baseline, PROFILES))
    profiles = unique(ledger["profiles"], lambda x: (x["producer"], x["artifact_class"], x["profile"]),
                      "profile combination", errors)
    reconcile_set(pairs, set(profiles), "real profile combination", errors)
    for key, row in sorted(profiles.items()):
        check_status(row, "profile:" + str(key), errors, pending)
    syn = unique(ledger["synthetic_profiles"], lambda x: x["id"], "synthetic profile", errors)
    reconcile_set(synthetic, set(syn), "synthetic profile", errors)
    for key, row in sorted(syn.items()):
        check_status(row, "synthetic:" + key, errors, pending)

    for field, path in (("registry", REGISTRY), ("selectors_source", INVENTORY), ("profiles_source", PROFILES)):
        binding = ledger[field]
        if binding.get("path") != path or binding.get("blob") != git.blob(baseline, path):
            errors.append("stale declaration source: " + field)

    discovery = {}
    candidate_count = 0
    for path in ledger.get("discovery_files", []):
        if not safe_path(path).startswith(AUDIT):
            raise CensusError("invalid discovery shard path")
        shard = git.json(head, path)
        if shard.get("reviewed_commit") != baseline:
            errors.append("stale discovery shard: " + path)
        for row in shard["files"]:
            key = row["path"]
            if key in discovery:
                errors.append("duplicate discovery file: " + key)
            discovery[key] = row
            if key not in files or row.get("blob") != files[key]["blob"]:
                errors.append("stale discovery file identity: " + key)
            if row.get("extent") != "exact_size":
                pending.append("incomplete retrieval:" + key)
            if row.get("extent") == "exact_size" and row.get("received_bytes") != row.get("tree_bytes"):
                errors.append("inconsistent retrieved size: " + key)
            symbols = unique(row.get("symbols", []), lambda x: x["id"], "discovery symbol", errors)
            candidate_count += len(symbols)
            for identity, symbol in sorted(symbols.items()):
                check_status(symbol, "discovery symbol:" + identity, errors, pending)
                if symbol.get("status") in CLOSED and not symbol.get("semantic_node"):
                    errors.append("closed discovery symbol without semantic node: " + identity)
    reconcile_set(declared, declared & set(discovery), "declared retrieval record", errors)

    graph = {key: [] for key in ("nodes", "edges", "branches", "tests")}
    shard_paths = [ledger[key] for key in GRAPH_KEYS if key in ledger]
    shard_paths += ledger.get("additional_graph_files", [])
    for path in shard_paths:
        if not safe_path(path).startswith(AUDIT):
            raise CensusError("invalid graph shard path")
        shard = git.json(head, path)
        if shard.get("reviewed_commit") != baseline:
            errors.append("stale graph shard: " + path)
        for key in graph:
            graph[key].extend(shard.get(key, []))
    maps = {key: unique(rows, lambda x: x["id"], key, errors) for key, rows in graph.items()}
    for key, rows in maps.items():
        for identity, row in sorted(rows.items()):
            evidence(row, key + ":" + identity)
            check_status(row, key + ":" + identity, errors, pending)
            associations = row.get("producer_ids")
            if not associations or not set(associations) <= set(producers):
                pending.append("producer association:" + key + ":" + identity)
            if key == "edges":
                if row.get("from") not in maps["nodes"] or row.get("to") not in maps["nodes"]:
                    errors.append("broken graph edge: " + identity)
                if not all(row.get(k) for k in ("type", "condition", "failure", "evidence", "read_write")):
                    pending.append("edge semantics:" + identity)
            if key == "branches" and row.get("node") not in maps["nodes"]:
                errors.append("broken branch node: " + identity)
    edge_index = unique(ledger.get("edges", []), lambda x: x["id"], "edge index", errors)
    reconcile_set(set(maps["edges"]), set(edge_index), "edge index", errors)
    for key, row in edge_index.items():
        if key in maps["edges"] and row["status"] != maps["edges"][key]["status"]:
            errors.append("edge index disposition mismatch: " + key)

    entrypoints = unique(ledger.get("entrypoints", []), lambda x: x["id"], "entrypoint", errors)
    for key, row in sorted(entrypoints.items()):
        evidence(row, "entrypoint:" + key)
        check_status(row, "entrypoint:" + key, errors, pending)
        if row.get("producer") not in producers:
            errors.append("unknown entrypoint producer: " + key)
    for pid, row in producers.items():
        if row.get("status") in CLOSED and not (
                any(e["producer"] == pid for e in entrypoints.values())
                or row.get("no_entrypoint_reason")):
            errors.append("closed producer without entrypoint disposition: " + pid)
    for field in ("findings", "external_boundaries", "authority_seams"):
        rows = unique(ledger.get(field, []), lambda x: x["id"], field, errors)
        for key, row in sorted(rows.items()):
            check_status(row, field + ":" + key, errors, pending)
            if field == "findings" and (row.get("downstream_package") not in PACKAGES
                                      or not row.get("owner") or not row.get("evidence")):
                errors.append("finding ownership/evidence missing: " + key)
    if not ledger.get("authority_seams"):
        pending.append("authority seam census not closed")
    if not ledger.get("external_boundaries"):
        pending.append("external boundary census not closed")
    if ledger.get("unresolved_internal_edge_count") != 0:
        pending.append("internal edge discovery not closed")
    if not ledger.get("discovery_closed"):
        pending.append("source universe discovery not closed")
    gates = unique(ledger["closure_gates"], lambda x: x["id"], "gate", errors)
    reconcile_set(GATES, set(gates), "closure gate", errors)
    for key, row in sorted(gates.items()):
        check_status(row, key, errors, pending)
        if row.get("status") in CLOSED and not row.get("evidence"):
            errors.append("closed gate without evidence: " + key)
    if ledger.get("disposition") == "source_reconciled" and (errors or pending):
        errors.append("false source closure: open or inconsistent records")
    return {
        "reviewed_commit": baseline, "publication_commit": head,
        "source_complete": ledger.get("disposition") == "source_reconciled" and not errors and not pending,
        "runtime_qualification": "not_established",
        "counts": {
            "producers": len(producers), "namespaces": sum(len(p["namespaces"]) for p in producers.values()),
            "declared_relationships": relationships, "declared_unique_files": len(declared),
            "candidate_files": len(files), "file_dispositions": dict(sorted(Counter(r["status"] for r in files.values()).items())),
            "retrieved_declared_files": len(declared & set(discovery)),
            "lexical_symbol_candidates": candidate_count,
            "graph_nodes": len(maps["nodes"]), "graph_edges": len(maps["edges"]),
            "branches": len(maps["branches"]), "tests": len(maps["tests"]),
            "entrypoints": len(entrypoints), "selectors": len(selectors), "real_profiles": len(profiles),
        },
        "errors": sorted(set(errors)), "open_items": sorted(set(pending)),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD", help="Tracked commit/ref to inspect")
    parser.add_argument("--metadata", action="append", default=[],
                        help="Emit static AST discovery for a tracked Python file, not a closure gate")
    args = parser.parse_args(argv)
    try:
        git = Git(ROOT)
        head = git.resolve(args.ref)
        if args.metadata:
            result = {"publication_commit": head, "source_complete": False,
                      "files": [dict(metadata(git.text(head, path), path),
                                     blob=git.blob(head, path), commit=head)
                                for path in sorted(set(args.metadata))]}
            print(json.dumps(result, sort_keys=True, indent=2))
            return 0
        result = reconcile(git, head)
        print(json.dumps(result, sort_keys=True, indent=2))
        return 0 if result["source_complete"] else 2
    except (CensusError, OSError, subprocess.SubprocessError, UnicodeError,
            ValueError, KeyError, TypeError, SyntaxError) as exc:
        # No raw subprocess output, environment values or local artifact data.
        print(json.dumps({"source_complete": False, "reason": type(exc).__name__}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
