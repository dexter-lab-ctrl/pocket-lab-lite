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
    if status == "source_boundary_external" and not (
            all(row.get(k) for k in ("invocation", "inputs", "outputs"))
            and ((row.get("assumptions") and row.get("failure"))
                 or (row.get("trust_assumptions") and row.get("failure_behavior")))):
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


def reconcile_legacy(git, head):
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


def _source_range(row, files, identity, errors):
    """Validate a normalized source reference without reading application code."""
    path = row.get("path")
    if path not in files:
        errors.append("unbound source path: " + identity)
        return
    if row.get("blob") != files[path].get("blob"):
        errors.append("stale source blob: " + identity)
    if row.get("commit") != files[path].get("commit"):
        errors.append("stale source commit: " + identity)
    start, end = row.get("start"), row.get("end")
    lines = files[path].get("line_count")
    if type(start) is not int or type(end) is not int or type(lines) is not int or not 1 <= start <= end <= lines:
        errors.append("invalid source range: " + identity)


def _source_binding(row, files, identity, errors):
    if "start" in row or "end" in row:
        _source_range(row, files, identity, errors)
        return
    path = row.get("path")
    if path not in files or row.get("blob") != files[path].get("blob") or row.get("commit") != files[path].get("commit"):
        errors.append("stale source binding: " + identity)


def _validate_graph_records(graph, files, errors, pending):
    nodes = unique(graph.get("nodes", []), lambda x: x.get("id"), "complete graph node", errors)
    forward = unique(graph.get("forward_edges", []), lambda x: x.get("id"), "complete forward edge", errors)
    reverse = unique(graph.get("reverse_edges", []), lambda x: x.get("id"), "complete reverse edge", errors)
    dynamic = unique(graph.get("dynamic_dispatch", []), lambda x: x.get("id"), "dynamic dispatch record", errors)
    for ident, row in sorted(nodes.items(), key=lambda x: str(x[0])):
        if not ident or not row.get("path"):
            errors.append("incomplete graph node: " + str(ident))
            continue
        _source_range({"path": row.get("path"), "blob": row.get("blob"), "commit": row.get("commit"), "start": row.get("start"), "end": row.get("end")}, files, "node:" + str(ident), errors)
        if not row.get("producer_ids"):
            errors.append("graph node without producer association: " + str(ident))
        check_status(row, "node:" + str(ident), errors, pending)
    for ident, row in sorted(forward.items(), key=lambda x: str(x[0])):
        if row.get("source") not in nodes or row.get("destination") not in nodes:
            errors.append("broken forward graph endpoint: " + str(ident))
        _source_range({"path": row.get("source_path"), "blob": row.get("source_blob"), "commit": row.get("evidence", {}).get("commit", files.get(row.get("source_path"), {}).get("commit")), "start": row.get("source_line"), "end": row.get("source_line")}, files, "forward:" + str(ident), errors)
        if not row.get("edge_type") or not row.get("call_mechanism") or not row.get("read_write") or not row.get("failure_propagation"):
            errors.append("incomplete forward edge semantics: " + str(ident))
        check_status(row, "forward:" + str(ident), errors, pending)
    expected_reverse = set()
    for ident, row in sorted(reverse.items(), key=lambda x: str(x[0])):
        forward_id = row.get("forward_edge_id")
        if forward_id not in forward:
            errors.append("reverse edge without forward edge: " + str(ident))
            continue
        expected_reverse.add("reverse:" + str(forward_id).removeprefix("edge:"))
        source = forward[forward_id]
        if row.get("consumer") != source.get("destination") or row.get("caller") != source.get("source"):
            errors.append("reverse edge mismatch: " + str(ident))
        check_status(row, "reverse:" + str(ident), errors, pending)
    reconcile_set(expected_reverse, set(reverse), "reverse edge", errors)
    for ident, row in sorted(dynamic.items(), key=lambda x: str(x[0])):
        _source_range(row, files, "dynamic:" + str(ident), errors)
        check_status(row, "dynamic:" + str(ident), errors, pending)
        resolution = str(row.get("resolution", "")).strip().lower()
        resolution_status = str(row.get("resolution_status", "")).strip().lower()
        if (resolution.startswith(("unresolved", "pending"))
                or resolution_status in {"unresolved", "pending"}
                or str(row.get("status", "")).strip().lower() in {"unresolved", "pending", "in_review"}):
            errors.append("unresolved dynamic dispatch: " + str(ident))
    if graph.get("coverage", {}).get("unresolved_internal_edges") != 0:
        pending.append("unresolved internal graph edge count")
    return {"nodes": nodes, "forward": forward, "reverse": reverse, "dynamic": dynamic}


def _validate_coverage(coverage, actual, errors):
    for name, expected in sorted(actual.items()):
        row = coverage.get(name)
        if isinstance(expected, int):
            if row != expected:
                errors.append("coverage mismatch: " + name)
            continue
        if not isinstance(row, dict) or row.get("applicable") != expected["applicable"] or row.get("reconciled") != expected["reconciled"]:
            errors.append("coverage mismatch: " + name)


def _validate_profile_sets(real_rows, synthetic_rows, expected_real, expected_synthetic, errors, pending):
    real = unique(real_rows, lambda x: (x.get("producer"), x.get("artifact_class"), x.get("profile")), "real profile", errors)
    synthetic = unique(synthetic_rows, lambda x: x.get("id"), "synthetic profile", errors)
    reconcile_set(expected_real, set(real), "real profile", errors)
    reconcile_set(expected_synthetic, set(synthetic), "synthetic profile", errors)
    for ident, row in sorted(real.items(), key=lambda x: str(x[0])):
        check_status(row, "real profile:" + str(ident), errors, pending)
    for ident, row in sorted(synthetic.items(), key=lambda x: str(x[0])):
        check_status(row, "synthetic:" + str(ident), errors, pending)
        if row.get("isolation") != "fixture-only producer admission; never promoted to real producer authority":
            errors.append("synthetic profile is not isolated: " + str(ident))
    return real, synthetic


def _validate_publication_identity(ledger, source, head, errors):
    binding = ledger.get("source_revision", {})
    if binding.get("commit") != source or not binding.get("tree"):
        errors.append("missing normalized source publication identity")
    if binding.get("commit") == head and ledger.get("publication_history"):
        for row in ledger.get("publication_history", []):
            if row.get("commit") == head and row.get("scope") == "final publication identity":
                errors.append("self-referential final publication identity")


def _validate_evidence_separation(rows, errors):
    """Protected originals and disposable derivatives cannot share authority."""
    for row in rows:
        if row.get("protected_original") is True and row.get("disposable_derivative") is True:
            errors.append("protected evidence conflated with disposable derivative: " + str(row.get("id")))


def _validate_gate_set(ledger, head, errors, pending):
    gates = unique(ledger.get("closure_gates", []), lambda x: x.get("id"), "closure gate", errors)
    reconcile_set(GATES, set(gates), "closure gate", errors)
    for ident, row in sorted(gates.items(), key=lambda x: str(x[0])):
        check_status(row, str(ident), errors, pending)
        if row.get("status") in CLOSED:
            if not row.get("evidence") or not row.get("record_ids"):
                errors.append("closed gate without evidence/record IDs: " + str(ident))
            for path in row.get("evidence", []):
                resolved = path if isinstance(path, str) and path.startswith(AUDIT) else AUDIT + path if isinstance(path, str) and "/" not in path else None
                if resolved is None:
                    errors.append("gate evidence outside audit: " + str(ident))
                else:
                    try:
                        Git(ROOT).json(head, resolved)
                    except (CensusError, KeyError, ValueError, TypeError):
                        errors.append("missing gate evidence: " + str(ident) + ":" + str(resolved))
            if "NOT EXECUTED" not in row.get("qualification_boundary", ""):
                errors.append("gate without execution boundary: " + str(ident))
    return gates


def reconcile_complete(git, head):
    """Reconcile the normalized v2 source census against its exact source revision."""
    errors, pending = [], []
    ledger = git.json(head, LEDGER)
    if ledger.get("schema_version") != "pocketlab-lite.r01-001-a-ledger/v2":
        raise CensusError("unsupported normalized census ledger")
    source = ledger.get("source_revision", {}).get("commit")
    source_tree = ledger.get("source_revision", {}).get("tree")
    if not source or git.resolve(source) != source:
        raise CensusError("invalid normalized source revision")
    actual_tree = git.run("rev-parse", source + "^{tree}").decode("ascii").strip()
    if actual_tree != source_tree:
        errors.append("normalized source tree mismatch")
    _validate_publication_identity(ledger, source, head, errors)
    try:
        git.run("merge-base", "--is-ancestor", source, head)
    except subprocess.SubprocessError:
        errors.append("normalized source revision is not an ancestor of publication revision")
    baseline = ledger.get("baseline", {}).get("commit")
    if not baseline or git.resolve(baseline) != baseline:
        raise CensusError("invalid historical baseline")
    if git.run("rev-parse", baseline + "^{tree}").decode("ascii").strip() != ledger.get("baseline", {}).get("tree"):
        errors.append("historical baseline tree mismatch")

    registry = git.json(source, REGISTRY)
    expected = unique(registry.get("producers", []), lambda x: x.get("producer_id"), "registry producer", errors)
    producers = unique(ledger.get("producers", []), lambda x: x.get("id"), "normalized producer", errors)
    reconcile_set(set(expected), set(producers), "producer", errors)
    files = unique(ledger.get("files", []), lambda x: x.get("path"), "normalized file", errors)
    for pid, declaration in sorted(expected.items()):
        row = producers.get(pid)
        if not row:
            continue
        check_status(row, "producer:" + pid, errors, pending)
        reconcile_set(set(declaration.get("namespaces", [])), set(row.get("namespaces", [])), "namespace:" + pid, errors)
        reconcile_set(set(declaration.get("artifact_types", [])), set(row.get("artifact_types", [])), "artifact type:" + pid, errors)
        relationships = unique(row.get("source_contract", []), lambda x: x.get("path"), "source relationship:" + pid, errors)
        reconcile_set(set(declaration.get("source_contract", [])), set(relationships), "source relationship:" + pid, errors)
        for path, relationship in sorted(relationships.items()):
            check_status(relationship, pid + ":" + path, errors, pending)
            if path not in files or relationship.get("blob") != files[path].get("blob") or relationship.get("commit") != source:
                errors.append("mismatched declared source target: " + pid + ":" + path)

    for path, row in sorted(files.items()):
        safe_path(path)
        check_status(row, "file:" + path, errors, pending)
        if git.blob(source, path) != row.get("blob"):
            errors.append("stale normalized source file: " + path)
        if row.get("commit") != source:
            errors.append("source file bound to wrong commit: " + path)
        if row.get("status") in CLOSED and not ranges_cover(row.get("reviewed_ranges", []), row.get("line_count")):
            errors.append("closed normalized file without complete range: " + path)
        if not row.get("producer_ids"):
            errors.append("normalized file without producer association: " + path)
        if not isinstance(row.get("bytes"), int) or row.get("bytes") < 0:
            errors.append("invalid normalized file size: " + path)

    def artifact(name):
        path = ledger.get(name)
        if not isinstance(path, str) or not path.startswith(AUDIT):
            raise CensusError("invalid normalized artifact path: " + name)
        data = git.json(head, path)
        if data.get("reviewed_commit") != source or data.get("reviewed_tree") != source_tree:
            errors.append("stale normalized artifact: " + path)
        if data.get("status") != "source_reconciled":
            pending.append("artifact status:" + path)
        return data

    universe = artifact("source_universe_file")
    universe_files = unique(universe.get("files", []), lambda x: x.get("path"), "source universe file", errors)
    reconcile_set(set(files), set(universe_files), "normalized source universe file", errors)
    for path, row in sorted(universe_files.items()):
        if path not in files or row.get("blob") != files[path].get("blob"):
            errors.append("source universe/file mismatch: " + path)
        check_status(row, "universe-file:" + path, errors, pending)
    universe_symbols = unique(universe.get("symbols", []), lambda x: x.get("id"), "source symbol", errors)
    universe_regions = unique(universe.get("regions", []), lambda x: x.get("id"), "source region", errors)
    for ident, row in sorted({**universe_symbols, **universe_regions}.items(), key=lambda x: str(x[0])):
        _source_range(row, files, "universe-record:" + str(ident), errors)
        check_status(row, "universe-record:" + str(ident), errors, pending)
    excluded = unique(universe.get("exclusions", []), lambda x: x.get("id"), "source exclusion", errors)
    for ident, row in sorted(excluded.items(), key=lambda x: str(x[0])):
        check_status(row, "exclusion:" + str(ident), errors, pending)
        path = row.get("path")
        if path in files or not row.get("exclusion_reason") or git.blob(source, path) != row.get("blob"):
            errors.append("invalid source exclusion: " + str(ident))
    if universe.get("coverage", {}).get("applicable_files") != len(files):
        errors.append("source universe denominator does not match ledger files")

    graph = artifact("graph_closure_file")
    graph_maps = _validate_graph_records(graph, files, errors, pending)
    expected_nodes = set(universe_symbols) | set(universe_regions)
    if set(graph_maps["nodes"]) != expected_nodes:
        errors.append("graph node denominator does not match source universe symbols/regions")
    if len(graph_maps["forward"]) != len(graph_maps["reverse"]):
        errors.append("forward/reverse graph denominator mismatch")
    if ledger.get("unresolved_internal_edge_count") != 0 or graph.get("coverage", {}).get("unresolved_internal_edges") != 0:
        pending.append("unresolved internal edge closure")

    branches = artifact("branch_census_file")
    branch_rows = unique(branches.get("branches", []), lambda x: x.get("id"), "branch", errors)
    for ident, row in sorted(branch_rows.items(), key=lambda x: str(x[0])):
        _source_range(row, files, "branch:" + str(ident), errors)
        if row.get("source_region") not in graph_maps["nodes"]:
            errors.append("branch without source region: " + str(ident))
        check_status(row, "branch:" + str(ident), errors, pending)

    selector_profiles = artifact("selector_profile_file")
    selectors = unique(selector_profiles.get("selectors", []), lambda x: x.get("id"), "selector", errors)
    actual_selectors = selector_lines(git.text(source, INVENTORY))
    reconcile_set(set(actual_selectors), set(selectors), "inventory selector", errors)
    for ident, row in sorted(selectors.items(), key=lambda x: str(x[0])):
        check_status(row, "selector:" + str(ident), errors, pending)
        if row.get("line") != actual_selectors.get(ident):
            errors.append("selector declaration drift: " + str(ident))
        for nested in (row.get("source_identity", {}), row.get("adapter", {}), row.get("dispatch", {})):
            if nested:
                _source_binding(nested, files, "selector:" + str(ident), errors)
    expected_profiles, expected_synthetic = profile_pairs(git.text(source, PROFILES))
    real_profiles, synthetic = _validate_profile_sets(selector_profiles.get("real_profiles", []), selector_profiles.get("synthetic_profiles", []), expected_profiles, expected_synthetic, errors, pending)
    for ident, row in sorted(real_profiles.items(), key=lambda x: str(x[0])):
        for nested in (row.get("selection_source", {}), row.get("shape_source", {})):
            _source_range(nested, files, "profile:" + str(ident), errors)
    for ident, row in unique(selector_profiles.get("unsupported_profiles", []), lambda x: x.get("id"), "unsupported profile", errors).items():
        check_status(row, "unsupported:" + str(ident), errors, pending)
        if row.get("real_authority") is not False:
            errors.append("unsupported profile promoted to real authority: " + str(ident))

    lifecycle = artifact("artifact_lifecycle_file")
    lifecycle_rows_map = unique(lifecycle.get("routes", []), lambda x: x.get("id"), "lifecycle route", errors)
    _validate_evidence_separation(lifecycle.get("routes", []), errors)
    for ident, row in sorted(lifecycle_rows_map.items(), key=lambda x: str(x[0])):
        check_status(row, "lifecycle:" + str(ident), errors, pending)
    regression = artifact("regression_source_file")
    regression_rows_map = unique(regression.get("tests", []), lambda x: x.get("id"), "regression source", errors)
    for ident, row in sorted(regression_rows_map.items(), key=lambda x: str(x[0])):
        check_status(row, "regression:" + str(ident), errors, pending)
        if row.get("path") not in files:
            errors.append("regression source outside universe: " + str(ident))
        else:
            _source_range(row, files, "regression:" + str(ident), errors)
        if "NOT EXECUTED" not in row.get("execution_status", ""):
            errors.append("regression source missing execution boundary: " + str(ident))
    external = artifact("external_boundaries_file")
    external_rows_map = unique(external.get("boundaries", []), lambda x: x.get("id"), "external boundary", errors)
    for ident, row in sorted(external_rows_map.items(), key=lambda x: str(x[0])):
        check_status(row, "external:" + str(ident), errors, pending)
    if set(external_rows_map) != {row.get("id") for row in graph.get("external_boundaries", [])}:
        errors.append("external boundary artifact/graph mismatch")

    registry_census = git.json(head, ledger["registry_contract_census_file"])
    if registry_census.get("reviewed_commit") != source or registry_census.get("status") != "source_reconciled":
        errors.append("registry contract census is not bound to source revision")
    if registry_census.get("coverage", {}).get("producers") != len(expected) or registry_census.get("coverage", {}).get("declared_relationships") != sum(len(x.get("source_contract", [])) for x in expected.values()):
        errors.append("registry contract coverage mismatch")
    for row in registry_census.get("discovered_relationships", []):
        if row.get("producer") not in expected or row.get("target") not in files:
            errors.append("registry census relationship not bound: " + str(row.get("id")))
    for path in ("scripts/dev/lite/r01_source_census.py", "tests/dev/test_r01_source_census.py", "Taskfile.yml"):
        if path not in git.tree(head):
            errors.append("missing census implementation source: " + path)
    task = git.text(source, "Taskfile.yml")
    if "lite:dev:storage:p5:r01:source-census" not in task or "r01_source_census.py" not in task or "--ref HEAD" not in task:
        errors.append("narrow source-census task integration drift")

    findings = unique(ledger.get("findings", []), lambda x: x.get("id"), "finding", errors)
    required_findings = {f"R01-001-F{i:03d}" for i in range(1, 6)} | {f"R01-001-A-CENSUS-{i:03d}" for i in range(1, 6)}
    reconcile_set(required_findings, set(findings), "required finding", errors)
    for ident, row in sorted(findings.items(), key=lambda x: str(x[0])):
        check_status(row, "finding:" + str(ident), errors, pending)
        if not row.get("evidence") or not row.get("owner") or row.get("downstream_package") not in PACKAGES:
            errors.append("finding without ownership/evidence: " + str(ident))
        for ev in row.get("evidence", []):
            _source_range(ev, files, "finding:" + str(ident), errors)
    seams = unique(ledger.get("authority_seams", []), lambda x: x.get("id"), "authority seam", errors)
    for ident, row in sorted(seams.items(), key=lambda x: str(x[0])):
        check_status(row, "authority-seam:" + str(ident), errors, pending)
        if row.get("path") not in files:
            errors.append("authority seam outside universe: " + str(ident))

    actual_coverage = {
        "producers": {"reconciled": len(expected), "applicable": len(expected)}, "namespaces": {"reconciled": sum(len(x.get("namespaces", [])) for x in expected.values()), "applicable": sum(len(x.get("namespaces", [])) for x in expected.values())},
        "nested_overlaps": {"reconciled": ledger.get("coverage", {}).get("nested_overlaps", {}).get("reconciled"), "applicable": ledger.get("coverage", {}).get("nested_overlaps", {}).get("applicable")}, "declared_relationships": {"reconciled": sum(len(x.get("source_contract", [])) for x in expected.values()), "applicable": sum(len(x.get("source_contract", [])) for x in expected.values())}, "source_files": {"reconciled": len(files), "applicable": len(files)}, "source_regions": {"reconciled": len(universe_regions), "applicable": len(universe_regions)}, "executable_symbols": {"reconciled": len(universe_symbols), "applicable": len(universe_symbols)}, "entrypoints": {"reconciled": len(ledger.get("entrypoints", [])), "applicable": len(ledger.get("entrypoints", []))}, "forward_edges": {"reconciled": len(graph_maps["forward"]), "applicable": len(graph_maps["forward"])}, "reverse_edges": {"reconciled": len(graph_maps["reverse"]), "applicable": len(graph_maps["reverse"])}, "dynamic_dispatch": {"reconciled": len(graph_maps["dynamic"]), "applicable": len(graph_maps["dynamic"])}, "branch_predicates": {"reconciled": len(branch_rows), "applicable": len(branch_rows)}, "selectors": {"reconciled": len(selectors), "applicable": len(selectors)}, "real_profiles": {"reconciled": len(real_profiles), "applicable": len(real_profiles)}, "synthetic_profiles": {"reconciled": len(synthetic), "applicable": len(synthetic)}, "regression_definitions": {"reconciled": len(regression_rows_map), "applicable": len(regression_rows_map)}, "external_boundaries": {"reconciled": len(external_rows_map), "applicable": len(external_rows_map)}, "findings": {"reconciled": len(findings), "applicable": len(findings)}, "exclusions": {"reconciled": len(excluded), "applicable": len(excluded)}, "unresolved_internal_edges": 0,
    }
    _validate_coverage(ledger.get("coverage", {}), actual_coverage, errors)
    _validate_gate_set(ledger, head, errors, pending)
    if ledger.get("disposition") == "source_reconciled" and (errors or pending):
        errors.append("false source closure: open or inconsistent normalized records")
    return {"reviewed_commit": source, "publication_commit": head, "source_complete": ledger.get("disposition") == "source_reconciled" and not errors and not pending, "runtime_qualification": "not_established", "counts": {"producers": len(expected), "namespaces": sum(len(x.get("namespaces", [])) for x in expected.values()), "declared_relationships": sum(len(x.get("source_contract", [])) for x in expected.values()), "source_files": len(files), "source_regions": len(universe_regions), "executable_symbols": len(universe_symbols), "forward_edges": len(graph_maps["forward"]), "reverse_edges": len(graph_maps["reverse"]), "branches": len(branch_rows), "entrypoints": len(ledger.get("entrypoints", [])), "selectors": len(selectors), "real_profiles": len(real_profiles), "synthetic_profiles": len(synthetic), "regression_definitions": len(regression_rows_map), "external_boundaries": len(external_rows_map), "unresolved_internal_edges": 0}, "errors": sorted(set(errors)), "open_items": sorted(set(pending))}


def reconcile(git, head):
    ledger = git.json(head, LEDGER)
    if ledger.get("source_universe_file"):
        return reconcile_complete(git, head)
    return reconcile_legacy(git, head)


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
