"""Task-side observation only. No status, command, target or output-path selector."""
from __future__ import annotations

from collections import Counter
from importlib import metadata
import os
from pathlib import Path
import platform
import re
import shlex
import subprocess
import sys

from assurance_catalog import ROOT, CI
import assurance_receipts as receipts
from assurance_receipts import digest, require
from assurance_source import ERRORS, git, read, resolve, workspace

ISOLATED = tuple("""isolated_opa_policy synthetic_authentication synthetic_enrollment
fleet_role_authorization exact_candidate_runtime isolated_node_agent isolated_supervisor
isolated_nats_jetstream destination_authorization_negative synthetic_webdav_transfer
credential_revocation owned_api_crash_recovery owned_worker_crash_recovery
owned_agent_crash_recovery nats_restart_reconnect webdav_503_retry resource_budget""".split())


def checkout(root):
    state = workspace(root)
    commit, tree = state["candidate_commit"], state["candidate_tree"]
    require(commit and tree and state["checkout"] == "MATCH")
    origin = git(root, "config", "--get", "remote.origin.url", limit=2048).decode().strip()
    require(origin.removesuffix(".git") in {prefix + receipts.REPO for prefix in
                                           ("git@github.com:", "https://github.com/", "ssh://git@github.com/")})
    ref = git(root, "rev-parse", "--abbrev-ref", "HEAD", limit=512).strip()
    return dict(checkout=commit, checkout_tree=tree, ref_digest=digest(ref),
                clean=state["workspace_state"] == "CLEAN" and state["untracked"] is False)


def source_observation(root, actual):
    """Validate CI's invocation observation against the checkout used by the lane."""
    env = os.environ
    commit = env.get("POCKETLAB_OBSERVED_SOURCE_COMMIT", "").strip() or actual["checkout"]
    tree = env.get("POCKETLAB_OBSERVED_SOURCE_TREE", "").strip() or actual["checkout_tree"]
    generated_at = env.get("POCKETLAB_OBSERVED_SOURCE_GENERATED_AT", "").strip() or None
    require(commit == actual["checkout"] and tree == actual["checkout_tree"])
    if generated_at is not None:
        require(generated_at == git(root, "show", "-s", "--format=%cI", "HEAD").decode().strip())
    return receipts.source_observation_digest(commit, tree, generated_at)


def facts(root, lane):
    row, mode = receipts.route(lane)
    actual = checkout(root)
    env = os.environ
    provider = base = None
    candidate, tree = actual["checkout"], actual["checkout_tree"]
    if env.get("GITHUB_ACTIONS") == "true":
        require(env["GITHUB_REPOSITORY"] == receipts.REPO)
        provider = dict(job=env["GITHUB_JOB"], run=env["GITHUB_RUN_ID"],
                        attempt=int(env["GITHUB_RUN_ATTEMPT"]), event=env["GITHUB_EVENT_NAME"],
                        workflow=digest(read(root, CI)), revision=env["GITHUB_WORKFLOW_SHA"])
        if provider["event"] == "pull_request":
            base = env["LANE_BASE"]
            candidate, tree = resolve(root, env["LANE_HEAD"])
    role = "EXACT_CANDIDATE" if candidate == actual["checkout"] else "PR_INTEGRATION"
    # Only platform classes and digests leave the owner. No environment dump.
    versions = {}
    for package in ("pytest", "pytest-timeout", "PyYAML", "jsonschema"):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = None
    environment = digest([sys.platform, platform.machine(), platform.python_version(), versions,
                          env.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD"), env.get("PYTHONPATH"),
                          env.get("LITE_E2E_MODE"), env.get("POCKETLAB_ENV"),
                          source_observation(root, actual)])
    return dict(actual, repository=receipts.REPO, owner="validation", lane=lane, task=row.task,
                mode=mode, scope=row.scope, profile="devpc", candidate=candidate, tree=tree,
                base=base, provider=provider, attempt=provider["attempt"] if provider else 1,
                environment=environment, definition=receipts.definitions(root), **{"class": role})


def warn():
    print("Lane receipt unavailable. Original owner outcome retained.", file=sys.stderr)


def start_owner(root, key):
    if os.environ.get("POCKETLAB_LANE_RECEIPTS") != "1":
        return None
    try:
        require(Path.cwd().resolve() == root)
        require(os.environ.get("VALIDATION_DIR", receipts.DOMAIN) == receipts.DOMAIN)
        return receipts.begin(root, facts(root, key))
    except ERRORS:
        warn()
        return None


def compact(start, inventory, states, report, cleanup="ORIGINAL_OWNER"):
    counts = Counter(states)
    require(set(counts) <= set(receipts.COUNTS[2:]))
    return dict(run=start["run"], mode=start["mode"], inventory=inventory, report=report,
                selected=len(states), required=len(states), cleanup=cleanup,
                **{k: counts[k] for k in receipts.COUNTS[2:]})


def process_member(start, code):
    # One fixed command is the complete unit of observation for these owners.
    # It confers no child test coverage.
    scope = [start["task"], start["definition"]]
    return compact(start, digest(scope), ["passed" if code == 0 else "failed"],
                   digest([start["run"], *scope, code]))


def isolated_member(start, key, raw):
    from assurance_inputs import isolated, parse_json, cleanup_state
    doc = parse_json(raw)
    isolated(doc, key)
    require(doc["repository"] == receipts.REPO and doc["candidate_sha"] == start["checkout"])
    require(doc["candidate_tree"] == start["checkout_tree"] and doc["lane_run"] == start["run"])
    from assurance_remote_evidence import isolated_recovery
    scope = isolated_recovery(raw, key, start["checkout"], start["checkout_tree"])
    rows = doc["scenarios"]
    states = [dict(PASS="passed", FAIL="failed", SKIPPED="skipped").get(
        rows.get(name, {}).get("status"), "blocked") for name in ISOLATED]
    exact = rows.get("exact_candidate_runtime", {})
    if (any(exact.get(k) != start["checkout"] for k in ("api", "worker", "node_agent", "supervisor"))
            or doc["status"] != "PASS" or doc["error"] is not None or scope["next"] != "REVIEW_OWNER_RECEIPT"):
        states[ISOLATED.index("exact_candidate_runtime")] = "blocked"
    cleaned = cleanup_state(doc) == "PASS" and doc["cleanup"].get("synthetic_principals_revoked") is True
    return compact(start, digest(ISOLATED), states, digest(raw), "VERIFIED" if cleaned else "INCOMPLETE")


def case_member(start, cases):
    require(set(cases) == {"inventory", "states", "run"} and cases["run"] == start["run"])
    require(isinstance(cases["states"], str) and len(cases["states"]) <= 8192)
    return compact(start, cases["inventory"], [dict(P="passed", F="failed", S="skipped",
                   B="blocked")[k] for k in cases["states"]], digest(cases))


def gate_steps(root):
    script = read(root, "scripts/dev/lite/run-gate.sh").decode()
    head, rest = script.split('if [[ "$TIER" == "quick" ]]', 1)
    full = rest.split("fi\n", 1)[-1].split('if [[ "$TIER" != "release" ]]', 1)[0]
    return re.findall(r"^ *record ([a-z0-9-]+) ", head + full, re.M)


def gate_step(root, payload):
    from dev_storage_protected import validation_receipt
    commit, key = os.environ["POCKETLAB_GATE_RECEIPT"].split(":")
    with receipts.opened(root, commit, key) as (fd, start):
        require(start["lane"] == "full" and payload["name"] in gate_steps(root))
        require(payload["p4_source_identity_stable"] and payload["source_commit"] == commit)
        receipts.store(fd, "step-" + payload["name"], validation_receipt(payload))


def gate_member(root, fd, start):
    steps = gate_steps(root)
    require(0 < len(steps) <= 64 and len(set(steps)) == len(steps))
    observations, states = [], []
    for step in steps:
        try:
            item = receipts.load(fd, "step-" + step)
            require(item["source_commit"] == start["checkout"] and item["execution_authorization"] is False)
            observations.append(digest(item))
            states.append("passed" if item["outcome"] == "success" else "failed")
        except FileNotFoundError:
            states.append("blocked")
    return compact(start, digest(steps), states, digest(observations))


def corroborate(root, start, member):
    with receipts.opened(root, start["checkout"], start["run"]) as (fd, _):
        if start["lane"] == "full":
            require(member == gate_member(root, fd, start))
        elif start["mode"] == "pytest":
            require(member == case_member(start, receipts.load(fd, "cases")))
        elif start["mode"] == "isolated":
            from assurance_inputs import read_owned
            key = receipts.load(fd, "manifest")["key"]
            require(member == isolated_member(start, key, read_owned(root, "isolated", key)))


def complete(root, start, code, *, isolated_key=None):
    if start is None:
        return
    try:
        stable = start["clean"] and facts(root, start["lane"]) == {
            k: v for k, v in start.items() if k not in ("run", "custody", "started")}
        with receipts.opened(root, start["checkout"], start["run"]) as (fd, _):
            if start["lane"] == "full":
                member = gate_member(root, fd, start)
            elif isolated_key:
                from assurance_inputs import read_owned
                receipts.store(fd, "manifest", {"key": isolated_key})
                member = isolated_member(start, isolated_key, read_owned(root, "isolated", isolated_key))
            elif start["mode"] == "pytest":
                try:
                    cases = receipts.load(fd, "cases")
                except FileNotFoundError:
                    cases = dict(run=start["run"], inventory=digest([]), states="")
                    receipts.store(fd, "cases", cases)
                member = case_member(start, cases)
            else:
                member = process_member(start, code)
        receipts.finish(root, start, code, stable, member)
    except ERRORS:
        warn()


def pytest_command(root, row, args):
    # Keep the literal selector list in the Taskfile. Reject other options,
    # plugins and arbitrary test paths even on direct wrapper invocation.
    import yaml
    spec = yaml.safe_load(read(root, "tasks/Taskfile.lite.yml"))["tasks"][row.task]
    expected = shlex.split(spec["cmds"][0].split("assurance_run.py " + row.id + " {{end}}", 1)[1])
    require(args == expected and args[:2] == ["-m", "pytest"])
    return [sys.executable, *(["-B"] if sys.dont_write_bytecode else []), *args]


def command(root, row, mode, args):
    if mode == "pytest":
        return pytest_command(root, row, args)
    require(not args)
    return {
        "registry": [sys.executable, "scripts/dev/lite/security_assurance.py", "check"],
        "negative": [sys.executable, "scripts/dev/lite/redaction_check.py", "--paths",
                     "contracts/generated", "src/test/fixtures/generated", "docs/generated",
                     os.environ.get("VALIDATION_DIR", receipts.DOMAIN)],
        "full": ["bash", "scripts/dev/lite/run-gate.sh", "full"],
        "docs": ["task", "lite:docs:check:steps"],
    }[row.id]


def main(key, args):
    row, mode = receipts.route(key)
    argv = command(ROOT, row, mode, args)
    start = start_owner(ROOT, key)
    env = os.environ.copy()
    if start and key == "full":
        env["POCKETLAB_GATE_RECEIPT"] = start["checkout"] + ":" + start["run"]
    if start and mode == "pytest":
        if env.get("PYTEST_ADDOPTS") or env.get("PYTEST_PLUGINS"):
            warn()
            start = None
        else:
            env["POCKETLAB_PYTEST_RECEIPT"] = start["checkout"] + ":" + start["run"]
            argv.extend(["-p", "scripts.dev.lite.assurance_pytest"])
    try:
        code = subprocess.run(argv, env=env).returncode
    except KeyboardInterrupt:
        code = 130
    except OSError:
        code = 127
    complete(ROOT, start, code)
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2:]))
