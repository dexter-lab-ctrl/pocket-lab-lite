#!/usr/bin/env python3
"""R01 live qualification coordinator: exact Enhanced collection and anchor read.

The independent policy is mandatory. This continuation implements real case
collection and current external anchor readback, not independent receipt
signing, machine cutover or full R01 closure. No operation runs as root.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, relative_dir, require_private
from dev_storage_receipts import atomic_record, exists, lock, record
from dev_storage_r01_live_policy import OPS, load, readiness
from dev_storage_r01_live_status import ROOT, git, historical, oid
from dev_storage_trust_anchor import Client, _socket_exchange

VERSION = "pocketlab-lite.r01-live-run/v1"
LIMIT = 64 * 1024
STAGES = ("github", "pypi", "anchor")
MISSING = ("independent-case-signing-service", "independent-anchor-transition-qualification",
           "independent-runtime-signing-orchestration", "runtime-recovery-reconciliation",
           "independent-egress-enforcement-observation", "full-reconciliation",
           "automatic-terminal-credential-lifecycle", "persistent-key-rotation")


class Blocked(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def code(exc):
    value = str(exc)
    return value if re.fullmatch(r"(QLI|P[345])_[A-Z0-9_]{1,110}", value) else "QLI_PREREQUISITE_OR_EFFECT_UNPROVED"


def binding(policy, digest):
    return {"source_head": policy["source_head"], "source_tree": policy["source_tree"],
            "workspace": policy["workspace"], "policy_digest": digest}


def same_policy(expected):
    policy, actual = load()
    if actual != expected:
        raise Blocked("QLI_POLICY_CHANGED")
    return policy


def _slot(digest):
    if not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise Blocked("QLI_POLICY_PIN_INVALID")
    return "ql-i-" + digest


def review_for(policy, run_id):
    return {"repository": policy["repository"], "branch": policy["branch"],
            "source_head": policy["source_head"], "source_tree": policy["source_tree"],
            "workspace": policy["workspace"], "contracts_digest": policy["contracts_digest"],
            "qualification_run_id": run_id,
            "executor_id": hashlib.sha256(bytes.fromhex(policy["reviewer_public_key"])).hexdigest(),
            "producer_id": "developer-tool-cache",
            "artifact_class": "managed-cache-generation-payload",
            "capabilities": ["archive", "recover"], "profile_id": "p4-managed-cache-payload/v1"}


def _env(policy, home):
    # No inherited tokens, proxy, PM2, runtime, Python, Git or NATS overrides.
    # Keep the lexical interpreter directory for the approved venv.
    env = {"PATH": str(Path(sys.executable).absolute().parent) + ":" + os.defpath,
           "HOME": str(home), "TMPDIR": str(home), "TMP": str(home), "TEMP": str(home),
           "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
           "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "POCKETLAB_P4_CGROUP_PARENT": policy["cgroup_parent"],
           "POCKETLAB_P4_CGROUP_IDENTITY": policy["cgroup_identity"]}
    return env


def _invoke(policy, path, args, home, seconds):
    # Fixed existing script paths only; no candidate-supplied shell command.
    if path not in ("dev_storage_qualification_preflight.py", "dev_storage_case_runner.py"):
        raise Blocked("QLI_COMMAND_NOT_SUPPORTED")
    checkout = Path(policy["checkout"])
    # The existing P4 case owner bounds workload stdout, time and cgroup.
    # This parent does not report raw subprocess output or kill unrelated PIDs.
    result = subprocess.run([sys.executable, str(checkout / "scripts/dev/lite" / path), *args],
                            cwd=checkout, env=_env(policy, home),
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=seconds, check=False)
    if result.returncode:
        raise Blocked("QLI_P4_CASE_BLOCKED" if path.endswith("case_runner.py")
                      else "QLI_P4_PREFLIGHT_BLOCKED")


def preflight(policy, home):
    _invoke(policy, "dev_storage_qualification_preflight.py",
            ["--expected-head", policy["source_head"], "--expected-tree", policy["source_tree"],
             "--expected-branch", policy["branch"], "--expected-workspace", policy["workspace"],
             "--expected-contracts", policy["contracts_digest"]], home, 120)


def draft_readback(policy, run_id, case, output):
    """Check unsigned local P4 receipt; never substitute for independent signing."""
    import dev_storage_case_evidence as cases
    review = review_for(policy, run_id)
    with absolute_dir(output) as fd:
        require_private(fd)
        body = record(fd, case + ".draft.json", limit=LIMIT)
    p.validate_schema("p4-qualification-case-receipt", {"body": body, "signature": "0" * 128})
    catalog = cases.load_catalog()
    definition = [row for row in catalog["cases"] if row["case_id"] == case]
    if len(definition) != 1:
        raise Blocked("QLI_CASE_DEFINITION_CHANGED")
    definition = definition[0]
    from dev_storage_activation import binding_for_workspace
    from dev_storage_summary_authority import _integration_digest
    expected_binding = binding_for_workspace(policy["workspace"], review["producer_id"],
        _integration_digest(), review["capabilities"], artifact_class=review["artifact_class"])
    if (body["schema_version"] != cases.CASE_V5 or body["result"] != "passed"
            or body["case_id"] != case or body["qualification_run_id"] != run_id
            or body["source_head"] != policy["source_head"]
            or body["source_tree"] != policy["source_tree"]
            or body["executor_id"] != review["executor_id"]
            or body["binding"] != expected_binding
            or body["definition_digest"] != p.digest(definition)
            or body["assurance_profile"] != "enhanced"
            or body["assurance_classification"] != "ENHANCED_REQUIRED"
            or body["evidence_payload_digest"] != p.digest(body["evidence_payload"])):
        raise Blocked("QLI_P4_DRAFT_BINDING_INVALID")
    budget = cases.resource_limits(definition, binding=expected_binding, catalog=catalog)
    cases.verify_fixture(body, definition, expected_binding)
    cases.verify_resources(body["evidence_payload"]["resources"], budget)
    return {"draft_digest": p.digest(body), "case_id": case,
            "status": "collected_unsigned", "independent_signature": False}


def signed_readback(policy, run_id, case, output):
    """Import only a matching independently signed P4 receipt, without a key."""
    from dev_storage_case_evidence import _verify
    draft = draft_readback(policy, run_id, case, output)
    with absolute_dir(output) as fd:
        require_private(fd)
        if not exists(fd, case + ".signed.json"):
            return draft
        signed = record(fd, case + ".signed.json", limit=LIMIT)
    p.validate_schema("p4-qualification-case-receipt", signed)
    if p.digest(signed["body"]) != draft["draft_digest"]:
        raise Blocked("QLI_INDEPENDENT_RECEIPT_DRAFT_CHANGED")
    _verify(policy["reviewer_public_key"], signed["signature"], signed["body"])
    return {**draft, "status": "independent_signature_verified",
            "independent_signature": True, "signed_receipt_digest": p.digest(signed),
            "independent_live_readback": "not_established_by_signature_alone"}


def collect(policy, scope, run_id, stage_dir):
    case = scope["case_id"]
    if case not in OPS[:2] or scope["classification"] != "ENHANCED_REQUIRED":
        raise Blocked("QLI_LIVE_SCOPE_UNSUPPORTED")
    with absolute_dir(stage_dir) as fd:
        require_private(fd)
        atomic_record(fd, "review.json", review_for(policy, run_id), limit=16 * 1024)
        os.mkdir("output", 0o700, dir_fd=fd)
        os.fsync(fd)
    output = stage_dir / "output"
    _invoke(policy, "dev_storage_case_runner.py", [
        "collect", "--real-producer", "--review", str(stage_dir / "review.json"),
        "--case-id", case, "--output", str(output),
        "--intent", "collect-case:" + run_id + ":" + case,
    ], stage_dir, scope["resource_budget"]["seconds"] + 60)
    return draft_readback(policy, run_id, case, output)


def anchor_read(policy):
    """Fresh signed nonce and pinned current checkpoint from existing live service."""
    expected = policy["anchor"]
    root, path = Path(policy["checkout"]), Path(expected["socket"])
    client = Client(expected["public_key"],
        lambda request: _socket_exchange(root, path, request, expected_uid=expected["service_uid"]))
    view = client.request(expected["workspace"], "read")
    current = view["current"]
    if (view["pending"] is not None or current is None
            or current["sequence"] != expected["sequence"]
            or p.digest(current) != expected["checkpoint_digest"]):
        raise Blocked("QLI_EXTERNAL_CHECKPOINT_CHANGED_OR_PENDING")
    return {"status": "current_read_verified", "checkpoint_digest": p.digest(current),
            "sequence": current["sequence"], "transition_qualification": False}


def _manifest(fd, expected):
    m = record(fd, "run.json", limit=LIMIT)
    if (set(m) != {"schema_version", "run_id", "binding", "created_at"}
            or m["schema_version"] != VERSION or m["binding"] != expected
            or not re.fullmatch(r"[a-f0-9]{32}", m["run_id"])):
        raise Blocked("QLI_RUN_BINDING_CHANGED")
    return m


@contextmanager
def open_run(policy, digest, *, create=False):
    parent = Path(policy["evidence_root"])
    name = _slot(digest)
    expected = binding(policy, digest)
    with absolute_dir(parent) as fd:
        require_private(fd)
        if create:
            try:
                os.mkdir(name, 0o700, dir_fd=fd)
                os.fsync(fd)
            except FileExistsError:
                raise Blocked("QLI_EXISTING_RUN_USE_RESUME") from None
        with relative_dir(fd, name, private=True) as run:
            with lock(run, timeout=0):
                if create:
                    atomic_record(run, "run.json", {"schema_version": VERSION,
                        "run_id": uuid.uuid4().hex, "binding": expected, "created_at": now()})
                yield run, parent / name, _manifest(run, expected)


def stage_record(fd, stage, run):
    if not exists(fd, stage):
        return None
    with relative_dir(fd, stage, private=True) as child:
        if not exists(child, "started.json"):
            raise Blocked("QLI_STAGE_EFFECT_UNCERTAIN")
        start = record(child, "started.json", limit=LIMIT)
        if start.get("run_id") != run["run_id"] or start.get("stage") != stage or start.get("binding") != run["binding"]:
            raise Blocked("QLI_STAGE_BINDING_CHANGED")
        if not exists(child, "terminal.json"):
            raise Blocked("QLI_STAGE_EFFECT_UNCERTAIN")
        result = record(child, "terminal.json", limit=LIMIT)
        if (result.get("run_id") != run["run_id"] or result.get("stage") != stage
                or result.get("binding") != run["binding"] or result.get("started_digest") != p.digest(start)):
            raise Blocked("QLI_STAGE_BINDING_CHANGED")
        if result.get("status") != "observed":
            raise Blocked("QLI_STAGE_RECONCILIATION_REQUIRED")
        return result


def run_stage(fd, run_dir, run, stage, execute, verify):
    if stage not in STAGES:
        raise Blocked("QLI_STAGE_UNSUPPORTED")
    prior = stage_record(fd, stage, run)
    if prior is not None:
        # Only readback of known terminal observations, never replay an effect.
        if prior["observation"] != verify(run_dir / stage):
            raise Blocked("QLI_STAGE_READBACK_CHANGED")
        return prior
    os.mkdir(stage, 0o700, dir_fd=fd)
    os.fsync(fd)
    with relative_dir(fd, stage, private=True) as child:
        start = {"run_id": run["run_id"], "stage": stage,
                 "binding": run["binding"], "started_at": now()}
        atomic_record(child, "started.json", start)
        # Any error/interruption after started.json leaves an unresolved
        # stage. No failure is reinterpreted as proof of quiescence.
        observation = execute(run_dir / stage)
        result = {"run_id": run["run_id"], "stage": stage, "binding": run["binding"],
                  "started_digest": p.digest(start), "completed_at": now(),
                  "status": "observed", "observation": observation}
        atomic_record(child, "terminal.json", result)
        return result


def orchestrate(root, *, resume=False):
    policy, digest = load()
    scopes = readiness(root, policy)
    results = {}
    with open_run(policy, digest, create=not resume) as (fd, directory, run):
        preflight(policy, directory)
        for stage, case in zip(STAGES[:2], OPS[:2]):
            same_policy(digest)
            readiness(root, policy)
            result = run_stage(fd, directory, run, stage,
                lambda target: collect(policy, scopes[case], run["run_id"], target),
                lambda target: draft_readback(policy, run["run_id"], case, target / "output"))
            results[stage] = signed_readback(policy, run["run_id"], case, directory / stage / "output")
        same_policy(digest)
        readiness(root, policy)
        result = run_stage(fd, directory, run, "anchor",
            lambda _: anchor_read(policy), lambda _: anchor_read(policy))
        results["anchor"] = result["observation"]
        same_policy(digest)
        readiness(root, policy)
        return {"status": "partial", "run_id": run["run_id"],
                "source_identity": run["binding"], "observations": results,
                "remaining_source": list(MISSING), "execution_authorization": False,
                "production_access": False}


def status(root):
    report = {"status": "blocked", "source_identity": None, "run_id": None,
              "observations": {}, "host_readiness": "not_established",
              "remaining_source": list(MISSING), "host_changes_applied": False,
              "execution_authorization": False, "production_access": False}
    try:
        report["source_identity"] = {"source_head": oid(git(root, "rev-parse", "HEAD")),
                                     "source_tree": oid(git(root, "rev-parse", "HEAD^{tree}"))}
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        report["historical_qualification"] = historical(root)
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        report["historical_qualification"] = None
    try:
        policy, digest = load()
        report["source_identity"] = binding(policy, digest)
        readiness(root, policy)
        report["host_readiness"] = "local_prerequisites_observed"
        # A ready namespace pin is not independently measured egress policy.
        with absolute_dir(Path(policy["evidence_root"])) as parent:
            if not exists(parent, _slot(digest)):
                report["reason_code"] = "QLI_NO_RUN_AND_SOURCE_INCOMPLETE"
                return report
        with open_run(policy, digest) as (fd, directory, run):
            report["run_id"] = run["run_id"]
            for stage in STAGES:
                value = stage_record(fd, stage, run)
                if value:
                    if stage in STAGES[:2]:
                        case = OPS[STAGES.index(stage)]
                        report["observations"][stage] = signed_readback(policy, run["run_id"], case, directory / stage / "output")
                    else:
                        report["observations"][stage] = value["observation"]
        report["status"] = "partial"
        report["reason_code"] = "QLI_FULL_WORKFLOW_SOURCE_INCOMPLETE"
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        report["reason_code"] = code(exc)
        if report["reason_code"] in ("QLI_STAGE_EFFECT_UNCERTAIN", "QLI_STAGE_RECONCILIATION_REQUIRED"):
            report["status"] = "recovery-required"
        elif report["reason_code"] == "P3_LOCK_BUSY":
            report["reason_code"] = "QLI_RUN_LEASE_HELD"
    return report


def render(report, command):
    print("POCKET LAB LITE")
    print("Developer Qualification Environment" if command == "setup" else "R01 Live Qualification")
    print("-" * 56)
    print("Status:", report["status"].upper())
    if report.get("host_readiness"):
        print("Local prerequisites:", report["host_readiness"].replace("_", " "))
    if report.get("run_id"):
        print("Run:", report["run_id"])
    if report.get("reason_code"):
        print("Reason:", report["reason_code"])
    for stage, value in report.get("observations", {}).items():
        print(stage + ":", value["status"].replace("_", " "))
    print("Production access: denied")
    print("Full qualification: not established")
    if report.get("reason_code") == "QLI_ADMINISTRATOR_POLICY_REQUIRED":
        print("Next: independent administrator establishes reviewed policy and isolated resources.")
    else:
        print("Next: reconcile any uncertain effect; complete remaining independent qualification source.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("qualify", "resume", "status", "setup"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = (orchestrate(ROOT, resume=args.command == "resume")
                  if args.command in ("qualify", "resume") else status(ROOT))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        report = {"status": "blocked", "reason_code": code(exc),
                  "remaining_source": list(MISSING), "execution_authorization": False,
                  "production_access": False}
    if args.json:
        print(json.dumps(report, sort_keys=True, separators=(",", ":")))
    else:
        render(report, args.command)
    return 2  # No current path establishes full independent qualification.


if __name__ == "__main__":
    raise SystemExit(main())
