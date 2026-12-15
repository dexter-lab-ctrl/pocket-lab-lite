#!/usr/bin/env python3
"""Read-only consistency gate for the R01-001-B authority matrix.

The matrix is source evidence, not a runtime authority and not a qualification
receipt.  This checker reads immutable Git blobs and the committed matrix only;
it never imports Pocket Lab Lite modules or touches producer, SQLite, trust or
filesystem state.
"""
from __future__ import annotations

import argparse
import ast
from functools import lru_cache
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]
AUDIT = "contracts/dev-storage/audit/r01-001-b/"
MATRIX = AUDIT + "authority-matrix.json"
REGISTRY = "contracts/dev-storage/producer-registry.json"
PROFILES = "scripts/dev/lite/dev_storage_profiles.py"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")

REAL = frozenset({
    ("pocketlab-lite.docs-playwright", "deterministic-completion-summary", "p4-small-completion-summary/v1"),
    ("pocketlab-lite.docs-playwright", "sanitized-test-report-tree", "p4-generated-tree/v1"),
    ("browser-tests", "deterministic-completion-summary", "p4-small-completion-summary/v1"),
    ("browser-tests", "sanitized-test-report-tree", "p4-generated-tree/v1"),
    ("security-assurance", "sanitized-validation-summary", "p4-small-completion-summary/v1"),
    ("qualification-controller", "controller-cleanup-summary", "p4-small-completion-summary/v1"),
    ("coordinated-runtime", "runtime-cleanup-summary", "p4-small-completion-summary/v1"),
    ("source-packaging", "developer-source-package", "p4-managed-compressed-package/v1"),
    ("developer-tool-cache", "managed-cache-generation-payload", "p4-managed-cache-payload/v1"),
})
SYNTHETIC = frozenset({
    ("p3-qualification-fixture", "profile-tree", "p4-generated-tree/v1"),
    ("p3-qualification-fixture", "profile-compressed", "p4-large-compressed-file/v1"),
})
AXES = frozenset({
    "namespace_owner", "producer_registration", "workspace_identity",
    "run_identity", "metadata_owner", "class_profile", "terminal_outcome",
    "current_proof", "reference_closure", "holds_replacement",
    "p2_decision", "p3_lifecycle", "p4_execution", "p5_accounting",
    "sqlite_projection",
})
NON_GRANTS = frozenset({
    "approval", "activation", "qualification", "deletion", "lifecycle",
    "trust", "filesystem_mutation",
})
REAL_CLASSES = (
    "deterministic-completion-summary", "sanitized-test-report-tree",
    "sanitized-validation-summary", "controller-cleanup-summary",
    "runtime-cleanup-summary", "developer-source-package",
    "managed-cache-generation-payload",
)
REAL_PROFILES = (
    "p4-small-completion-summary/v1", "p4-generated-tree/v1",
    "p4-managed-compressed-package/v1", "p4-managed-cache-payload/v1",
    "p4-large-compressed-file/v1",
)


class MatrixError(ValueError):
    """A fail-closed matrix consistency error."""


def safe_path(path):
    if not isinstance(path, str) or not path or "\\" in path:
        raise MatrixError("noncanonical repository path")
    value = PurePosixPath(path)
    if (value.is_absolute() or value.as_posix() != path
            or any(part in {".", "..", ".git"} for part in value.parts)):
        raise MatrixError("noncanonical repository path")
    return path


def object_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise MatrixError("duplicate JSON member: " + key)
        result[key] = value
    return result


def decode_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=object_pairs)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise MatrixError("malformed JSON") from exc


class Git:
    """Read immutable tracked objects without importing repository code."""

    def __init__(self, root):
        self.root = root

    def run(self, *args, check=True):
        result = subprocess.run(
            ["git", "-C", str(self.root), *args], check=check,
            env={**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
                 "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_REPLACE_OBJECTS": "1"},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45,
        )
        return result

    def resolve(self, ref):
        result = self.run("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        value = result.stdout.decode("ascii").strip()
        if not HEX40.fullmatch(value):
            raise MatrixError("invalid commit identity")
        return value

    def tree_identity(self, commit):
        value = self.run("rev-parse", commit + "^{tree}").stdout.decode("ascii").strip()
        if not HEX40.fullmatch(value):
            raise MatrixError("invalid tree identity")
        return value

    def is_ancestor(self, ancestor, descendant):
        return self.run("merge-base", "--is-ancestor", ancestor, descendant,
                        check=False).returncode == 0

    @lru_cache(maxsize=8)
    def tree(self, commit):
        entries = {}
        raw = self.run("ls-tree", "-r", "-z", "--full-tree", commit).stdout
        for row in raw.split(b"\0"):
            if not row:
                continue
            identity, name = row.split(b"\t", 1)
            mode, kind, blob = identity.decode("ascii").split()
            path = safe_path(name.decode("utf-8"))
            entries[path] = (mode, kind, blob)
        return entries

    def blob(self, commit, path):
        value = self.tree(commit).get(safe_path(path))
        if not value or value[1] != "blob" or value[0] not in {"100644", "100755"}:
            raise MatrixError("missing/nonregular tracked source: " + path)
        return value[2]

    @lru_cache(maxsize=512)
    def text(self, commit, path):
        return self.run("cat-file", "blob", self.blob(commit, path)).stdout.decode("utf-8")

    def json(self, commit, path):
        return decode_json(self.text(commit, path))


def _assignment(module, name):
    values = []
    for node in module.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == name for target in node.targets):
            values.append(node.value)
    if len(values) != 1:
        raise MatrixError("missing/ambiguous declaration: " + name)
    return values[0]


def static_real_profiles(source):
    """Extract the declared real set without evaluating repository source."""
    module = ast.parse(source, filename=PROFILES)

    def literal(name):
        return ast.literal_eval(_assignment(module, name))

    summaries = ast.literal_eval(_assignment(module, "SUMMARY_PRODUCERS").args[0])
    components = literal("COMPONENTS")
    real = _assignment(module, "REAL_PRODUCERS")
    if not isinstance(real, ast.BinOp) or not isinstance(real.op, ast.BitOr):
        raise MatrixError("real producer declaration changed")
    additional = ast.literal_eval(real.right)
    if additional != {"source-packaging", "developer-tool-cache"}:
        raise MatrixError("real producer extension changed")
    classes = [node for node in module.body
               if isinstance(node, ast.FunctionDef) and node.name == "classes_for"]
    if len(classes) != 1:
        raise MatrixError("classes_for declaration changed")
    summary_classes = None
    for node in classes[0].body:
        if (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                and isinstance(node.test.comparators[0], ast.Name)
                and node.test.comparators[0].id == "SUMMARY_PRODUCERS"
                and len(node.body) == 1 and isinstance(node.body[0], ast.Return)):
            summary_classes = ast.literal_eval(node.body[0].value)
    if summary_classes != {"deterministic-completion-summary", "sanitized-test-report-tree"}:
        raise MatrixError("summary class declaration changed")
    small = literal("SMALL")
    tree = literal("TREE")
    result = {(producer, artifact_class,
               tree if artifact_class == "sanitized-test-report-tree" else small)
              for producer in summaries for artifact_class in summary_classes}
    result |= {(producer, row[0], small) for producer, row in components.items()}
    result |= {("source-packaging", literal("PACKAGE_CLASS"), literal("PACKAGE")),
               ("developer-tool-cache", literal("CACHE_CLASS"), literal("CACHE"))}
    return result


def _error(errors, message):
    errors.append(message)


def validate_structure(document, producer_ids):
    """Validate matrix relationships without accessing the repository."""
    errors = []
    if document.get("schema_version") != "pocketlab-lite.r01-001-b-authority-matrix/v1":
        _error(errors, "matrix schema version is not v1")
    if document.get("package") != "R01-001-B":
        _error(errors, "matrix package is not R01-001-B")
    if document.get("status") != "source_reconciled":
        _error(errors, "matrix is not source-reconciled")
    reviewed = document.get("reviewed_source", {})
    if (not HEX40.fullmatch(str(reviewed.get("commit", "")))
            or not HEX40.fullmatch(str(reviewed.get("tree", "")))):
        _error(errors, "invalid reviewed source identity")

    evidence = document.get("source_evidence", [])
    evidence_by_id = {}
    for row in evidence:
        ident = row.get("id")
        if not isinstance(ident, str) or ident in evidence_by_id:
            _error(errors, "duplicate or invalid source evidence id: " + str(ident))
        evidence_by_id[ident] = row
        ref = row.get("ref", {})
        if (ref.get("commit") != reviewed.get("commit") or not isinstance(ref.get("path"), str)
                or not isinstance(ref.get("start"), int) or not isinstance(ref.get("end"), int)):
            _error(errors, "source evidence is not bound to reviewed source: " + str(ident))

    def evidence_refs(rows, owner):
        if not isinstance(rows, list) or not rows:
            _error(errors, owner + " has no source evidence")
            return
        for ident in rows:
            if ident not in evidence_by_id:
                _error(errors, owner + " references missing source evidence: " + str(ident))

    axis_rows = document.get("binding_axes", [])
    axis_ids = {row.get("id") for row in axis_rows}
    if axis_ids != AXES or len(axis_rows) != len(AXES):
        _error(errors, "binding axis denominator does not equal the required authority axes")
    for row in axis_rows:
        if row.get("status") != "source_reconciled":
            _error(errors, "unreconciled binding axis: " + str(row.get("id")))
        evidence_refs(row.get("source_evidence"), "binding axis " + str(row.get("id")))
        if not row.get("conservative_failure"):
            _error(errors, "binding axis lacks conservative failure behavior: " + str(row.get("id")))

    producers = document.get("producer_dispositions", [])
    producer_set = {row.get("producer_id") for row in producers}
    if producer_set != set(producer_ids) or len(producers) != len(producer_ids):
        _error(errors, "producer disposition denominator does not equal registry")
    for row in producers:
        evidence_refs(row.get("source_evidence"), "producer " + str(row.get("producer_id")))
        if row.get("authority_grant") != "none":
            _error(errors, "producer disposition grants authority: " + str(row.get("producer_id")))

    real_rows = document.get("real_combinations", [])
    real_set = {(row.get("producer_id"), row.get("artifact_class"), row.get("profile_id"))
                for row in real_rows}
    if real_set != set(REAL) or len(real_rows) != len(REAL):
        _error(errors, "real combination denominator does not equal source-declared set")
    for row in real_rows:
        ident = str(row.get("id"))
        evidence_refs(row.get("source_evidence"), "real combination " + ident)
        if row.get("status") != "source_reconciled" or row.get("authority_grant") != "none":
            _error(errors, "real combination is not conservative/source-reconciled: " + ident)
        required = set(row.get("required_binding_axes", []))
        if required != AXES:
            _error(errors, "real combination does not cover every binding axis: " + ident)
        if not row.get("negative_case_ids") and row.get("negative_case_group") != "all":
            _error(errors, "real combination has no negative paths: " + ident)

    synthetic_rows = document.get("synthetic_combinations", [])
    synthetic_set = {(row.get("producer_id"), row.get("fixture_kind"), row.get("profile_id"))
                     for row in synthetic_rows}
    if synthetic_set != set(SYNTHETIC) or len(synthetic_rows) != len(SYNTHETIC):
        _error(errors, "synthetic combination denominator is not exact")
    for row in synthetic_rows:
        ident = str(row.get("id"))
        evidence_refs(row.get("source_evidence"), "synthetic combination " + ident)
        if (row.get("real_authority") is not False
                or row.get("fixture_only") is not True
                or row.get("authority_grant") != "none"):
            _error(errors, "synthetic combination is not isolated: " + ident)

    unsupported = document.get("unsupported_matrix", {})
    rows = unsupported.get("producer_dispositions", [])
    if {row.get("producer_id") for row in rows} != set(producer_ids):
        _error(errors, "unsupported matrix does not cover every producer")
    candidate_count = len(producer_ids) * len(REAL_CLASSES) * len(REAL_PROFILES)
    if unsupported.get("real_candidate_count") != candidate_count:
        _error(errors, "unsupported real candidate denominator changed")
    if unsupported.get("supported_real_count") != len(REAL):
        _error(errors, "unsupported matrix supported count changed")
    if unsupported.get("unsupported_real_count") != candidate_count - len(REAL):
        _error(errors, "unsupported real count is not conservative")
    for row in rows:
        evidence_refs(row.get("source_evidence"), "unsupported disposition " + str(row.get("producer_id")))
        if row.get("outcome") != "reject_or_protect" or row.get("authority_grant") != "none":
            _error(errors, "unsupported disposition is not fail-closed: " + str(row.get("producer_id")))

    negative = document.get("negative_cases", [])
    negative_ids = {row.get("id") for row in negative}
    if len(negative_ids) != len(negative) or not negative:
        _error(errors, "negative case identifiers are missing or duplicated")
    for row in negative:
        ident = str(row.get("id"))
        evidence_refs(row.get("source_evidence"), "negative case " + ident)
        if row.get("result") not in {"reject", "protect", "defer", "unsupported"}:
            _error(errors, "negative case has nonconservative result: " + ident)
        if row.get("authority_grant") != "none":
            _error(errors, "negative case grants authority: " + ident)
        if not row.get("propagation"):
            _error(errors, "negative case lacks caller propagation: " + ident)
    for row in real_rows:
        if row.get("negative_case_group") == "all":
            continue
        missing = set(row.get("negative_case_ids", [])) - negative_ids
        for ident in sorted(missing):
            _error(errors, "real combination references missing negative case: " + ident)

    grants = set(document.get("non_grants", []))
    if not NON_GRANTS <= grants:
        _error(errors, "mandatory authority non-grants are incomplete")
    boundaries = document.get("external_boundaries", {})
    if boundaries.get("count") != 10 or boundaries.get("execution") != "not_executed":
        _error(errors, "external boundary disposition is incomplete")
    findings = {row.get("id") for row in document.get("findings", [])}
    if findings != {"R01-001-F001", "R01-001-F002", "R01-001-F003",
                    "R01-001-F004", "R01-001-F005"}:
        _error(errors, "F001-F005 are not all carried forward")
    for row in document.get("findings", []):
        evidence_refs(row.get("source_evidence"), "finding " + str(row.get("id")))
        if row.get("status") not in {"source_reconciled_with_finding", "deferred_downstream"}:
            _error(errors, "finding was silently closed: " + str(row.get("id")))
    coverage = document.get("coverage", {})
    for name, row in coverage.items():
        if not isinstance(row, dict) or row.get("reconciled") != row.get("applicable"):
            _error(errors, "coverage is not closed: " + str(name))
    if document.get("matrix_complete") is not True:
        _error(errors, "matrix completion flag is false")
    if document.get("qualification_boundary") != "source_matrix_only_independent_validation_pending":
        _error(errors, "qualification boundary changed")
    return errors


def validate_sources(document, git, ref):
    errors = []
    reviewed = document["reviewed_source"]
    source_commit = reviewed["commit"]
    if git.tree_identity(source_commit) != reviewed["tree"]:
        errors.append("reviewed source tree identity changed")
    if not git.is_ancestor(source_commit, ref):
        errors.append("reviewed source is not an ancestor of the checked ref")
    for row in document.get("source_evidence", []):
        ident = row.get("id")
        source = row.get("ref", {})
        try:
            path = safe_path(source["path"])
            blob = git.blob(source_commit, path)
            if blob != source.get("blob"):
                errors.append("stale source blob: " + str(ident))
            text = git.text(source_commit, path)
            line_count = len(text.splitlines())
            if (not isinstance(source.get("start"), int) or not isinstance(source.get("end"), int)
                    or source["start"] < 1 or source["end"] < source["start"]
                    or source["end"] > line_count):
                errors.append("invalid source range: " + str(ident))
            if not HEX40.fullmatch(str(source.get("blob", ""))):
                errors.append("invalid source blob: " + str(ident))
        except (KeyError, MatrixError, UnicodeDecodeError, subprocess.SubprocessError) as exc:
            errors.append("invalid source evidence " + str(ident) + ": " + str(exc))
    try:
        registry = git.json(source_commit, REGISTRY)
        producer_ids = {row["producer_id"] for row in registry["producers"]}
        if producer_ids != {row["producer_id"] for row in document["producer_dispositions"]}:
            errors.append("registry producer set changed")
        declared = static_real_profiles(git.text(source_commit, PROFILES))
        observed = {(row["producer_id"], row["artifact_class"], row["profile_id"])
                    for row in document["real_combinations"]}
        if declared != observed:
            errors.append("static real profile set changed")
    except (KeyError, MatrixError, SyntaxError, ValueError, subprocess.SubprocessError) as exc:
        errors.append("source declaration cannot be reconciled: " + str(exc))
    return errors, sorted(producer_ids) if 'producer_ids' in locals() else []


def check(ref):
    git = Git(ROOT)
    checked = git.resolve(ref)
    document = git.json(checked, MATRIX)
    errors = validate_structure(document, [])
    source_errors, producer_ids = validate_sources(document, git, checked)
    errors = [item for item in errors if "producer disposition denominator" not in item
              and "unsupported matrix does not cover" not in item]
    errors.extend(source_errors)
    errors.extend(validate_structure(document, producer_ids))
    if errors:
        return {"errors": sorted(set(errors)), "checked_commit": checked}
    return {
        "errors": [], "checked_commit": checked,
        "reviewed_commit": document["reviewed_source"]["commit"],
        "reviewed_tree": document["reviewed_source"]["tree"],
        "producers": len(document["producer_dispositions"]),
        "real_combinations": len(document["real_combinations"]),
        "synthetic_combinations": len(document["synthetic_combinations"]),
        "unsupported_real_combinations": document["unsupported_matrix"]["unsupported_real_count"],
        "binding_axes": len(document["binding_axes"]),
        "negative_cases": len(document["negative_cases"]),
        "external_boundaries": document["external_boundaries"]["count"],
        "matrix_complete": document["matrix_complete"],
        "qualification": document["qualification_boundary"],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ref", default="HEAD")
    args = parser.parse_args(argv)
    try:
        result = check(args.ref)
    except (MatrixError, OSError, subprocess.SubprocessError, UnicodeError) as exc:
        result = {"errors": [str(exc)]}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 1 if result.get("errors") else 0


if __name__ == "__main__":
    raise SystemExit(main())
