"""Companion to coordinated v2 prepare. No credential, reservation or run creation here."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import sys
import time

from assurance_catalog import CONTROLLER, LANES, ROOT
from assurance_doctor import READ_ERRORS, RUNS, capacity, posture
from assurance_plan import INVALID, build, incoming, schema
from assurance_source import DIGEST, canonical, digest, read, version

DEV = "scripts/dev/lite/"
LOCKS = ("package.json", "package-lock.json", "requirements-dev.txt",
         "pocket-lab-final-structure/runtime/requirements.txt", "requirements-ci-openapi-constraints.txt")
FIXTURES = tuple(DEV + name + ".py" for name in (
    "qualification_pm2", "qualification_trust_bootstrap", "run-coordinated-runtime-qualification"))
OWNERS = (*FIXTURES, *(DEV + name + ".py" for name in (
    "qualification_controller", "assurance_contract", "assurance_doctor", "backend_runtime_promotion",
    "dev_storage_admission", "dev_storage_reservation", "dev_storage_profiles",
    "dev_storage_controller_recovery", "dev_storage_r04_coordination")),
    "pocket-lab-final-structure/runtime/api_fastapi/services/lite_harness.py",
    "contracts/dev-storage/p5-r03-controller-owner.schema.json", "contracts/assurance/contract.schema.json")
BINARIES = {"nats": "nats-server", "opa": "opa", "caddy": "caddy"}
CONTROLS = ("NATS_SERVER_BIN", "CADDY_BIN", "OPA_BIN", "NPM_BIN",
            "POCKETLAB_P4_STANDARD_RESERVATION", "POCKETLAB_QUALIFICATION_CONTEXT",
            "POCKETLAB_P4_QUALIFICATION_TMPDIR")
TTL = 1440
LANE = next(row for row in LANES if row.id == "controller")
LIMIT = 512 * 1024 * 1024
ROUTE = "coordinated-prepare/v1"


def require(condition, code="CONTRACT_MISMATCH"):
    if not condition:
        raise ValueError(code)


def file_hash(path, limit=LIMIT):
    """Read one fixed local binary/artifact. Avoid unbounded buffers and special files."""
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= limit, "FILE_UNAVAILABLE")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    start = time.monotonic()
    result = hashlib.sha256()
    with os.fdopen(fd, "rb") as stream:
        require(os.path.samestat(before, os.fstat(fd)))
        remaining = before.st_size
        while remaining:
            chunk = stream.read(min(remaining, 1024 * 1024))
            require(chunk and time.monotonic() - start < 10, "BINARY_READ_LIMIT")
            remaining -= len(chunk)
            result.update(chunk)
        after = os.fstat(fd)
        require((before.st_mtime_ns, before.st_size) == (after.st_mtime_ns, after.st_size))
    return result.hexdigest()


def tool_paths():
    from qualification_controller import _find_binary, _node_for_npm
    selected = {key: _find_binary(None, value) for key, value in BINARIES.items()}
    selected["npm"] = _find_binary(None, "npm")
    selected["node"] = _node_for_npm(selected["npm"])
    require(selected["node"] == _find_binary(None, "node"))
    selected["python"] = Path(sys.executable).resolve(strict=True)
    selected["git"] = _find_binary(None, "git")
    return selected


def environment(root):
    import dev_storage_capacity as cap
    tools = tool_paths()
    require(sys.prefix != sys.base_prefix and cap.platform_kind() in {"linux", "wsl2"})
    require((root / "node_modules").is_dir() and not (root / "node_modules").is_symlink())
    npm = json.loads(read(tools["npm"].parent.parent, "package.json", 262144))
    require(npm["name"] == "npm" and re.fullmatch(r"\d+\.\d+\.\d+", npm["version"]))
    versions = dict(python=platform.python_version(), node=version(root, "node"), npm=npm["version"],
                    git=version(root, "git"), task=version(root, "task"))
    require(all(versions.values()) and shutil.which("task"), "TOOL_UNKNOWN")
    python_packages = {key: importlib.metadata.version(key) for key in
                       ("cryptography", "fastapi", "nats-py", "jsonschema", "PyYAML")}
    return dict(system=cap.platform_kind(), architecture=platform.machine(), versions=versions,
                binaries={k: file_hash(p) for k, p in tools.items()},
                python_packages=digest(python_packages),
                installed_lock=digest(read(root, "node_modules/.package-lock.json", 8_000_000)),
                locks={p: digest(read(root, p, 8_000_000)) for p in LOCKS},
                browser_java_fonts="NOT_APPLICABLE", service_versions="CONTENT_DIGEST",
                locale_timezone="NOT_PINNED")


def boundary(root):
    import dev_storage_reservation as slots
    from dev_storage_admission import tool_paths as destinations
    from dev_storage_r04_coordination import is_enrolled
    with slots.gate(root, shared=True) as (fd, workspace):
        old = slots.current(fd, workspace)
        require(not old or old["state"] != "active", "RESERVATION_BUSY")
        predecessor = slots.slot_fingerprint(workspace, old)
    return dict(workspace=workspace, predecessor=predecessor, coordinated=is_enrolled(root),
                destinations=slots.path_scope([root / RUNS, *destinations(npm=True, pip=True)]))


def resources(root, fence):
    import dev_storage_profiles as profiles
    import dev_storage_reservation as slots
    budgets = json.loads(read(root, "contracts/dev-storage/policy.json"))["budgets"]
    peak, inodes = slots.PEAKS[CONTROLLER]
    kind = slots.capacity.platform_kind()
    return dict(producer=slots.canonical_producer(CONTROLLER), mode="full-peak",
                peak_bytes=peak, peak_inodes=inodes, reserve_bytes=slots.reserve_floor(budgets, peak, kind),
                inode_floor_percent=budgets["inode_min_free_percent"],
                host_emergency_bytes=budgets["host_emergency_bytes"] if kind == "wsl2" else None,
                domains=["source", "private-run", "nested-evidence", "npm", "pip"] +
                        (["physical"] if kind == "wsl2" else []),
                custody={k: profiles.profile_for_class(CONTROLLER, k)
                         for k in sorted(profiles.classes_for(CONTROLLER))},
                fence=fence, reservation="ONLY_AT_ADMISSION")


def propose(root, base, candidate, *, admitted_fence=None):
    local = posture()
    require(local["environment"] in {"development", "dev", "test", "qualification"}
            and not any(local[k] for k in ("harness", "destructive", "owner"))
            and not any(key in os.environ for key in CONTROLS), "LOCAL_PROFILE_UNSAFE")
    plan = build(root, base, candidate, "qualification")
    source = plan["source"]
    require(not (INVALID | {"UNSUPPORTED_PATH", "SPECIAL_PATH", "SUBMODULE"}).intersection(plan["uncertainties"]) and source["workspace_state"] == "CLEAN"
            and source["checkout"] == "MATCH" and source["base_commit"] and source["candidate_commit"]
            and source["base_commit"] != source["candidate_commit"], "REPLAN")
    require(any(row["id"] == LANE.id and row["owner"] and row["route"] == LANE.task
                for row in plan["lanes"]), "ROUTE_UNKNOWN")
    fence = boundary(root) if admitted_fence is None else admitted_fence
    owners = {name: digest(read(root, name)) for name in OWNERS}
    value = dict(schema_version="assurance-contract/v1", source=source, plan_id=plan["plan_id"],
                 trust="LOCAL_COMMITTED_UNATTESTED", change_fingerprint=plan["change_fingerprint"],
                 inputs=plan["inputs"], implementation=digest(owners),
                 invocation=dict(route=ROUTE, lane=LANE.id, task=LANE.task, operation="prepare",
                                 requires=list(LANE.requires), ttl_minutes=TTL, election="explicit"),
                 environment=environment(root), resources=resources(root, fence),
                 fixtures={name: owners[name] for name in FIXTURES},
                 scenario="coordinated-runtime", seed="NOT_APPLICABLE",
                 isolation=dict(target="disposable-devpc", ports="controller-loopback",
                                process_owner="controller-run", state="private", run_id="ALLOCATED_BY_CONTROLLER"),
                 authority=dict(environment="qualification", purpose="security.assurance", profile="security-assurance-runner",
                                approval="NOT_ISSUED", synthetic_owner=False, production=False),
                 outputs=dict(manifest="pocketlab.coordinated-runtime-qualification/v2",
                              package="UNKNOWN_UNTIL_VERIFIED", custody="private-controller",
                              redaction="scripts/dev/lite/redaction_check.py",
                              cleanup="R03-owner-terminal", terminal=["PASS", "FAIL", "BLOCKED", "PARTIAL"]),
                 compatibility="EXACT_ONLY", execution_authorization=False)
    proposal = {**value, "contract_id": digest(value)}
    schema(root, "contract", proposal)
    return proposal


def verify(root, value, base, candidate):
    schema(root, "contract", value)
    expected = propose(root, base, candidate)
    require(canonical(expected) == canonical(value), "CONTRACT_STALE")
    # Re-observe rather than carrying available bytes or an approval into the proposal.
    report = capacity(root, CONTROLLER)
    require(report["status"] in ("VERIFIED", "PARTIAL") and report["reservation"] in ("none", "completed")
            and report["physical"] in ("VERIFIED", "NOT_APPLICABLE") and report["boundaries"]
            and all(code in {"P5_PHYSICAL_PREFERRED_TARGET", "P5_R04_WORKSPACE_NOT_ENROLLED"} for code in report["reasons"]),
            "ADMISSION_UNPROVEN")
    return expected


def prepare_input(root, args, stream):
    require(args.run_root is None and args.evidence_dir is None and args.ttl_minutes == TTL
            and all(getattr(args, name + "_bin") is None for name in ("npm", *BINARIES)),
            "PROFILE_OVERRIDE")
    value = incoming(stream)
    require(value["source"]["base_commit"] == args.baseline_sha
            and value["source"]["candidate_commit"] == args.candidate_sha)
    return verify(root, value, args.baseline_sha, args.candidate_sha)


def claim(value, reservation, run_id):
    import dev_storage_policy as policy
    source = value["source"]
    expected = value["resources"]
    require(reservation.get("reservation_created") is True and reservation["producer_id"] == CONTROLLER
            and reservation["workspace"] == expected["fence"]["workspace"]
            and reservation["source_head"] == source["candidate_commit"]
            and reservation["source_tree"] == source["candidate_tree"]
            and reservation["scope"] == policy.digest(run_id)
            and isinstance(reservation.get("r03_binding_digest"), str)
            and DIGEST.fullmatch(reservation["r03_binding_digest"])
            and reservation["admission_mode"] == "full-peak"
            and reservation["peak_bytes"] == expected["peak_bytes"]
            and reservation["peak_inodes"] == expected["peak_inodes"]
            and bool(reservation.get("r04_transaction_id")) == expected["fence"]["coordinated"],
            "CLAIM_CHANGED")


def check_tools(value, actual):
    require({key: file_hash(path) for key, path in actual.items()} ==
            {key: value["environment"]["binaries"][key] for key in actual}, "BINARY_CHANGED")


def observe_run(root, run, value):
    from dev_storage_fs import absolute_dir, identity
    from dev_storage_reservation import gate, current, exact
    source = value["source"]
    require(re.fullmatch("[a-f0-9]{24}", run["run_id"]))
    native = root / RUNS / run["run_id"]
    require(native.resolve() == native and str(native) == run["run_root"]
            and run["production_execution"] is False and run["p5_r03"] is True
            and run["baseline_sha"] == source["base_commit"] and run["candidate_sha"] == source["candidate_commit"]
            and run["paths"]["evidence"] == "evidence" and run["paths"]["manifest"] == "qualification-run.json")
    with absolute_dir(native) as fd:
        root_digest = digest(identity(fd))
    with gate(root, shared=True) as (fd, workspace):
        slot = current(fd, workspace)
        exact(slot, CONTROLLER, run["p5_reservation_id"], run["run_id"])
        require(workspace == value["resources"]["fence"]["workspace"]
                and slot["source_head"] == source["candidate_commit"]
                and slot["source_tree"] == source["candidate_tree"]
                and slot["recovery"]["run_id"] == run["run_id"])
        coordination = (slot.get("coordination") or {}).get("transaction_id")
    binaries = {key: native / "bin" / name for key, name in BINARIES.items()}
    require({k: str(v) for k, v in binaries.items()} == run["binaries"])
    require(all(p.resolve() == p for p in binaries.values()))
    require(str(tool_paths()["node"]) == run["node"])
    check_tools(value, {**binaries, "node": Path(run["node"])})
    require(Path(run["pm2"]["path"]) == native / "bin/pm2"
            and file_hash(native / "bin/pm2") == value["fixtures"][DEV + "qualification_pm2.py"])
    artifacts = {}
    for key in ("baseline", "candidate"):
        record = run["package"][key]
        sha = run[key + "_sha"]
        require(record["artifact"]["source_commit"] == record["pwa"]["source_commit"] == sha
                and record["artifact"]["status"] == "verified")
        for kind, path in (("artifact", native / (key + "-package/backend-artifact") /
                             ("pocketlab-lite-backend-" + sha + ".zip")),
                           ("pwa", native / (key + "-assets/assets/dist.zip"))):
            require(path.resolve() == path)
            actual = file_hash(path)
            require(actual == record[kind]["artifact_sha256"], "PACKAGE_CHANGED")
            artifacts[key + "_" + kind] = actual
    return dict(schema_version="assurance-observation/v1", contract_id=value["contract_id"],
                proposal=value, run_id=run["run_id"], root_digest=root_digest, ports_digest=digest(run["ports"]),
                paths_digest=digest(run["paths"]), owner_digest=run["p4_storage_owner_digest"],
                reservation_digest=digest(run["p5_reservation_id"]), coordination_digest=digest(coordination),
                packages=artifacts, execution_authorization=False)


def revalidate(root, run):
    record = run["assurance"]
    prior = record["proposal"]
    schema(root, "contract", prior)
    expected = propose(root, run["baseline_sha"], run["candidate_sha"],
                       admitted_fence=prior["resources"]["fence"])
    require(canonical(expected) == canonical(prior), "CONTRACT_STALE")
    require(canonical(observe_run(root, run, prior)) == canonical(record), "RECEIPT_CHANGED")


def report(root, args, checking):
    if args.lane != LANE.id:
        route = next(r for r in LANES if r.id == args.lane)
        require(not checking and not args.export, "ROUTE_UNSUPPORTED")
        return dict(command="contract:describe", lane=route.id, route=route.task, effect=route.effect,
                    coverage="DISCOVERY_ONLY", execution_authorization=False)
    value = (verify(root, incoming(sys.stdin.buffer), args.base, args.candidate) if checking
             else propose(root, args.base, args.candidate))
    return value


def render(view, report, details):
    if report.get("coverage"):
        view.line(f"{report['route']} | {report['coverage']} | {report['effect']}", "warn")
        return
    view.line("Proposed coordinated prepare | " + report["contract_id"], "info")
    view.line("Plan " + report["plan_id"] + " | " + report["trust"])
    view.line(f"task {LANE.task} | explicit prepare only | needs {' '.join(LANE.requires)}")
    view.line("Tools | " + canonical(report["environment"]["versions"]).decode())
    row = report["resources"]
    view.line(f"Full peak {row['peak_bytes']} bytes, {row['peak_inodes']} inodes | no reservation issued")
    if details:
        for field in ("inputs", "isolation", "authority", "resources", "fixtures", "outputs"):
            view.line(field + " | " + canonical(report[field]).decode())
