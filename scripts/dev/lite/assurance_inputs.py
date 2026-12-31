"""Closed evidence selectors, no discovery walk, no report-controlled paths."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import stat

from assurance_source import SHA, DIGEST, ERRORS, digest, resolve
from assurance_trace import Scope, capture, observe, opaque, project, require, STATES

FILES = {
    "playwright": "playwright-results.json",
    "junit": "playwright-junit.xml",
    "pytest": "pytest.xml",
    "vitest": "vitest.json",
    "validation": "validation-manifest.json",
}
FORMATS = (*FILES, "controller", "isolated", "security", "allure")
RUN = re.compile("[a-f0-9]{24}")
SECURITY = re.compile(r"qualification-\d{8}T\d{6}Z-\d{1,10}", re.ASCII)
UUID = re.compile("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MAX_BYTES = 2_000_000
MAX_ROWS = 512


def read_owned(root, kind, key):
    private = kind in ("controller", "isolated", "security")
    if kind in ("controller", "isolated"):
        require(RUN.fullmatch(key))
        if kind == "controller":
            directory, name = ".pocketlab-dev/qualification-runs/" + key, "qualification-run.json"
        else:
            # Only the two original defaults. Never honor a caller-supplied TMPDIR.
            retained = Path("/tmp/pocket-lab-lite-qualification-evidence")
            managed = root / ".pocketlab-dev/tmp/pocket-lab-lite-qualification-evidence"
            if os.path.lexists(managed / key):
                require(not os.path.lexists(retained / key))
                root = managed
            else:
                root = retained
            directory, name = key, "qualification-manifest.json"
    elif kind == "security":
        require(SECURITY.fullmatch(key))
        root = Path.home()
        directory, name = ".pocketlab-lite/evidence/runtime-security-assurance/" + key, "manifest.json"
    elif kind == "allure":
        require(UUID.fullmatch(key))
        directory, name = "allure-results", key + "-result.json"
    else:
        require(kind in FILES)
        directory, name = ".pocketlab-dev/validation", FILES[kind]
    raw = member(root, directory, name, private=private, private_dir=private and kind != "security")
    if kind in FILES and key:
        require(key == digest(raw))
    return raw


def member(root, directory, name, *, private=True, private_dir=False):
    """For fixed producer members only. Callers validate selectors before joining."""
    from dev_storage_fs import absolute_dir, relative_dir, require_private, open_member, stat_key
    with absolute_dir(root) as repo, relative_dir(repo, directory) as parent:
        if private_dir:
            require_private(parent)
        else:
            # Validation and security producers can use a 0755 directory.
            parent_stat = os.fstat(parent)
            require(parent_stat.st_uid == os.geteuid() and not parent_stat.st_mode & 0o022)
        with open_member(parent, name, private=private) as fd:
            before = os.fstat(fd)
            require(before.st_uid == os.geteuid() and not before.st_mode & 0o022 and
                    stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= MAX_BYTES)
            with os.fdopen(os.dup(fd), "rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            require(len(raw) == before.st_size and stat_key(before) == stat_key(os.fstat(fd)))
    return raw


def parse_json(raw):
    def unique(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs))
        return value

    require(0 < len(raw) <= MAX_BYTES)
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda _: require(False))
    require(isinstance(data, dict))
    return data


def checkout(root, commit):
    if not commit:
        return None, None
    require(SHA.fullmatch(commit))
    try:
        actual, tree = resolve(root, commit)
        require(actual == commit)
        return actual, tree
    except ERRORS:
        return commit, None


def controller(root, doc, key):
    from assurance_doctor import summary
    require(RUN.fullmatch(key))
    native = summary(doc, key, None, root)
    commit, tree = checkout(root, native["candidate"])
    contract = plan = None
    if "assurance" in doc:
        from assurance_plan import schema
        proof = doc["assurance"]
        value = proof["proposal"]
        schema(root, "contract", value)
        require(proof["schema_version"] == "assurance-observation/v1" and
                proof["run_id"] == key and proof["execution_authorization"] is False and
                proof["contract_id"] == value["contract_id"] ==
                digest({k: v for k, v in value.items() if k != "contract_id"}) and
                value["source"]["candidate_commit"] == commit and
                value["source"]["base_commit"] == doc["baseline_sha"] and
                value["source"]["candidate_tree"] == tree and DIGEST.fullmatch(value["plan_id"]))
        contract, plan = value["contract_id"], value["plan_id"]
    return native, commit, tree, contract, plan


def isolated(doc, key):
    require(RUN.fullmatch(key) and doc["schema_version"] == 1 and doc["run_id"] == key and
            doc["sanitized"] is True and doc["qualification_mode"] == "DEV-PC CANDIDATE" and
            SHA.fullmatch(doc["candidate_sha"]) and isinstance(doc["scenarios"], dict))
    for field in ("filesystem_root_bound", "destination_not_production", "production_credentials_removed",
                  "production_nats_not_used", "production_pm2_not_used", "synthetic_media_only"):
        require(doc["isolation_preflight"][field] is True)


def outcome(value):
    require(isinstance(value, str))
    token = value.upper().replace(" ", "_")
    return {"PASSED": "PASS", "FAILED": "FAIL", "TIMEDOUT": "FAIL", "ERROR": "FAIL",
            "NOT_RUN": "NOT_ASSESSED", "CANCELLED": "INTERRUPTED"}.get(
                token, token if token in STATES else "UNKNOWN")


def milliseconds(value):
    require(type(value) in (int, float) and 0 <= value <= 86_400_000)
    return int(value)


def browser_cases(doc):
    require("schema_version" not in doc and isinstance(doc["suites"], list))
    stack = list(reversed(doc["suites"]))
    count = 0
    while stack:
        suite = stack.pop()
        count += 1
        require(count + len(stack) <= MAX_ROWS)
        stack.extend(reversed(suite.get("suites", [])))
        for spec in suite["specs"]:
            for test in spec["tests"]:
                project_id = test.get("projectId") or test["projectName"]
                require(project_id and spec["id"])
                case = digest([spec["id"], project_id])
                for result in test["results"]:
                    count += 1
                    require(count <= MAX_ROWS and type(result["retry"]) is int and 0 <= result["retry"] < 32)
                    yield case, result["retry"] + 1, result


def browser_metadata(doc):
    meta = doc["config"]["metadata"]
    mode = meta.get("pocketlab_lite_mode")
    return (meta.get("gitCommit", {}).get("id"),
            "mocked" if mode == "mocked" else "live-report" if mode == "live" else "unknown")


def trace(root, kind, key, case, attempt):
    require(kind in ("controller", "isolated", "playwright", "pytest") and key)
    raw = read_owned(root, kind, key)
    receipt = digest(raw)
    if kind == "pytest":
        from assurance_results import junit
        from assurance_trace import restore_fixture
        require(receipt == key and attempt == 1 and case)
        links = []
        for index, _ in enumerate(junit(raw, kind, timelines=links)):
            require(index < MAX_ROWS)
        matches = [entry for entry in links if entry[0] == case]
        require(len(matches) == 1)
        _, scope, identity, encoded = matches[0]
        return restore_fixture(root, scope, identity, parse_json(encoded.encode()))
    doc = parse_json(raw)
    if kind == "playwright":
        require(case and key == receipt)
        selected = [r for c, n, r in browser_cases(doc) if c == case and n == attempt]
        require(len(selected) == 1)
        result = selected[0]
        commit, target = browser_metadata(doc)
        scope = Scope(key, case, attempt, kind, target, *checkout(root, commit), receipt)
        with capture(scope):
            observe(scope, "runner", case=case)
            observe(scope, "browser", outcome(result["status"]), case=case, wall=result.get("startTime"),
                    duration_ms=milliseconds(result["duration"]),
                    artifacts=[a["name"] for a in result.get("attachments", [])
                               if a.get("name") in ("trace", "screenshot", "video")])
            for index, step in enumerate(result.get("steps", [])[:128]):
                observe(scope, "browser", "FAIL" if step.get("error") else "OBSERVED",
                        case=case, step=index, wall=step.get("startTime"),
                        duration_ms=milliseconds(step["duration"]))
            return project(interrupted=result["status"] == "interrupted")
    require(attempt == 1 and case in (None, opaque(kind)))
    if kind == "controller":
        native, commit, tree, contract, plan = controller(root, doc, key)
    else:
        isolated(doc, key)
        commit, tree = checkout(root, doc["candidate_sha"])
        contract = plan = None
    scope = Scope(key, opaque(kind), 1, kind, "disposable", commit, tree, receipt, contract, plan)
    with capture(scope):
        observe(scope, "runner", outcome(doc["status"]), case=kind, reason="CHECKPOINT",
                wall=doc.get("finished_at"))
        if kind == "controller":
            for field, stage in (("cutover", "journal"), ("recovery", "recovery"), ("cleanup", "cleanup")):
                if doc.get(field):
                    observe(scope, stage, outcome(doc[field]["status"]), reason="CHECKPOINT",
                            **({"case": kind} if stage == "cleanup" else {}))
        else:
            for name, stage in (("owned_api_crash_recovery", "api"), ("owned_worker_crash_recovery", "worker"),
                                ("owned_agent_crash_recovery", "supervisor"), ("nats_restart_reconnect", "recovery")):
                if name in doc["scenarios"]:
                    observe(scope, stage, outcome(doc["scenarios"][name]["status"]), reason="CHECKPOINT")
            if doc.get("cleanup"):
                observe(scope, "cleanup", cleanup_state(doc), case=kind)
        return project()


def cleanup_state(doc):
    return "PASS" if all(doc["cleanup"].get(k) is True for k in
                         ("owned_processes_stopped", "worktree_removed", "temporary_root_removed")) else "PARTIAL"
