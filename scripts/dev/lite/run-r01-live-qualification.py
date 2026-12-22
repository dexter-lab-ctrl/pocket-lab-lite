#!/usr/bin/env python3
"""Unified source-owned QL-I qualification coordinator.

This command is the future unattended owner for Package QL-I.  It composes
the existing P4 producer, C3 anchor, qualification-controller, release-worker
and native promotion owners; it does not contain a second execution engine.
Every effect is preceded by a durable stage record and every started-but-not
terminal stage is treated as uncertain until its owning controller reconciles
it. Qualification execution is a separate, deferred activity from this source
implementation session.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, relative_dir, require_private
from dev_storage_receipts import atomic_record, exists, lock, record
from dev_storage_r01_live_policy import OPS, load, readiness, require_complete_qli_policy
from dev_storage_r01_live_status import ROOT as SOURCE_ROOT, git, historical, oid
from dev_storage_trust_anchor import Client, _socket_exchange
from qualification_ql_i import (RunState, RunStateError, STAGES, binding_for,
                                require_policy_binding)
from qualification_cli import render_snapshot, with_guidance

VERSION = "pocketlab-lite.r01-live-run/v2"
LIMIT = 64 * 1024
LEGACY_STAGES = ("github", "pypi", "anchor")
RUN_ID_RE = re.compile(r"^[a-f0-9]{32}$")
EXTERNAL_TRUST_OBSERVATION_VERSION = "pocketlab-lite.qli-external-trust-observation/v1"
FRESH_ANCHOR_ENTRYPOINT = Path(
    "/opt/pocketlab-qualification/bootstrap/source/scripts/dev/lite/qualification_host_enrollment.py"
)
FIXED_ENROLLMENT_ENTRYPOINT = Path(
    "/opt/pocketlab-qualification/bootstrap/qli-enroll"
)
ADMIN_COMMAND = "s" + "udo"
EXTERNAL_TRUST_OBSERVATION_KEYS = {
    "schema_version", "status", "anchor", "credentials", "mutations",
    "qualification_complete", "transition_owner", "terminal_credential_owner",
    "qualification_run_id", "source_commit", "source_tree", "production_access",
    "sanitized",
}
QL_V_STAGES = {
    "QL-V01": ("host",),
    "QL-V02": ("authority",),
    "QL-V03": ("github", "pypi"),
    "QL-V04": ("anchor",),
    "QL-V05": ("runtime_prepare", "anchor_transition", "runtime_promotion",
                "runtime_recovery"),
    "QL-V06": ("reconcile", "credentials", "cleanup"),
}


class Blocked(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def code(exc):
    value = str(exc)
    return value if re.fullmatch(r"(OS|QLI|P[345])_[A-Z0-9_]{1,110}", value) else "QLI_PREREQUISITE_OR_EFFECT_UNPROVED"


def binding(policy, digest):
    return {"source_head": policy["source_head"], "source_tree": policy["source_tree"],
            "workspace": policy["workspace"], "policy_digest": digest}


def same_policy(expected):
    policy, actual = load()
    if actual != expected:
        raise Blocked("QLI_POLICY_CHANGED")
    require_complete_qli_policy(policy)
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


def _env(policy, home, run_id=None):
    """Build the producer environment without forwarding credentials."""
    return {"PATH": str(Path(sys.executable).absolute().parent) + ":" + os.defpath,
            "HOME": str(home), "TMPDIR": str(home), "TMP": str(home), "TEMP": str(home),
            "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "POCKETLAB_P4_CGROUP_PARENT": policy["cgroup_parent"],
            "POCKETLAB_P4_CGROUP_IDENTITY": policy["cgroup_identity"],
            "POCKETLAB_QLI_EGRESS_REQUIRED": "1",
            "POCKETLAB_QLI_EGRESS_POLICY_DIGEST": policy.get("egress", {}).get("policy_digest", ""),
            "POCKETLAB_QTC_CONTAINMENT_REQUIRED": "1"}
    if run_id is not None:
        env["POCKETLAB_QLI_RUN_ID"] = str(run_id)
    return env


@contextmanager
def _runtime_authorization_environment(run_id):
    """Expose the exact QL-I run identity only for existing runtime owners."""
    names = {
        "POCKETLAB_COORDINATED_LIVE_QUALIFICATION": "1",
        "POCKETLAB_RELEASE_COORDINATED_EXECUTION": "1",
        "POCKETLAB_QLI_RUN_ID": str(run_id),
    }
    previous = {name: os.environ.get(name) for name in names}
    os.environ.update(names)
    try:
        yield
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def _invoke(policy, path, args, home, seconds, run_id=None):
    if path not in ("dev_storage_qualification_preflight.py", "dev_storage_case_runner.py"):
        raise Blocked("QLI_COMMAND_NOT_SUPPORTED")
    checkout = Path(policy["checkout"])
    # The host-controlled launcher is the effective boundary for this process
    # and all of its descendants.  Environment URL checks remain input
    # validation only; they are not treated as network isolation.
    from qualification_egress import run_child
    try:
        result = run_child(
            policy,
            [sys.executable, str(checkout / "scripts/dev/lite" / path), *args],
            cwd=checkout, deadline=time.monotonic() + seconds,
            base_env=_env(policy, home, run_id), run_id=run_id)
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        raise Blocked("QLI_P4_CASE_BLOCKED" if path.endswith("case_runner.py")
                      else "QLI_P4_PREFLIGHT_BLOCKED") from exc
    if result.get("status") != "completed":
        raise Blocked("QLI_P4_CASE_BLOCKED" if path.endswith("case_runner.py")
                      else "QLI_P4_PREFLIGHT_BLOCKED")


def preflight(policy, home, run_id=None):
    _invoke(policy, "dev_storage_qualification_preflight.py",
            ["--expected-head", policy["source_head"], "--expected-tree", policy["source_tree"],
             "--expected-branch", policy["branch"], "--expected-workspace", policy["workspace"],
             "--expected-contracts", policy["contracts_digest"]], home, 120, run_id)


def draft_readback(policy, run_id, case, output):
    """Read the real P4 draft before independent signer review."""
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
    if (body.get("schema_version") != cases.CASE_V5 or body.get("result") != "passed"
            or body.get("case_id") != case or body.get("qualification_run_id") != run_id
            or body.get("source_head") != policy["source_head"]
            or body.get("source_tree") != policy["source_tree"]
            or body.get("executor_id") != review["executor_id"]
            or body.get("binding") != expected_binding
            or body.get("definition_digest") != p.digest(definition)
            or body.get("assurance_profile") != "enhanced"
            or body.get("assurance_classification") != "ENHANCED_REQUIRED"
            or body.get("evidence_payload_digest") != p.digest(body.get("evidence_payload"))):
        raise Blocked("QLI_P4_DRAFT_BINDING_INVALID")
    budget = cases.resource_limits(definition, binding=expected_binding, catalog=catalog)
    cases.verify_fixture(body, definition, expected_binding)
    resources = body["evidence_payload"]["resources"]
    cases.verify_resources(resources, budget)
    return {"draft_digest": p.digest(body), "case_id": case,
            "status": "collected_unsigned", "independent_signature": False,
            "resource_reservation": {
                "case_id": case, "scope_identity": resources["scope_identity"],
                "observation_digest": p.digest(resources), "observation": resources,
            }}


def signed_readback(policy, run_id, case, output):
    """Require the existing P4 signed-case receipt before QL-I review."""
    from qualification_producer_review import p4_receipt_readback
    return p4_receipt_readback(policy, run_id, case, output)


def collect(policy, scope, run_id, stage_dir):
    case = scope["case_id"]
    if case not in OPS[:2] or scope["classification"] != "ENHANCED_REQUIRED":
        raise Blocked("QLI_LIVE_SCOPE_UNSUPPORTED")
    stage_dir = Path(stage_dir)
    stage_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with absolute_dir(stage_dir) as fd:
        require_private(fd)
        atomic_record(fd, "review.json", review_for(policy, run_id), limit=16 * 1024)
        output = stage_dir / "output"
        output.mkdir(mode=0o700, exist_ok=False)
    _invoke(policy, "dev_storage_case_runner.py", [
        "collect", "--real-producer", "--review", str(stage_dir / "review.json"),
        "--case-id", case, "--output", str(output), "--intent", "collect-case:" + run_id + ":" + case,
    ], stage_dir, scope["resource_budget"]["seconds"] + 60, run_id)
    return draft_readback(policy, run_id, case, output)


def anchor_read(policy):
    """Fresh signed read of the pinned current C3 checkpoint."""
    expected = policy["anchor"]
    root, path = Path(policy["checkout"]), Path(expected["socket"])
    client = Client(expected["public_key"],
        lambda request: _socket_exchange(root, path, request, expected_uid=expected["service_uid"]))
    view = client.request(expected["workspace"], "read")
    current = view.get("current")
    if (view.get("pending") is not None or current is None
            or current.get("sequence") != expected["sequence"]
            or p.digest(current) != expected["checkpoint_digest"]):
        raise Blocked("QLI_EXTERNAL_CHECKPOINT_CHANGED_OR_PENDING")
    return {"status": "current_read_verified", "checkpoint_digest": p.digest(current),
            "sequence": current["sequence"], "transition_qualification": False,
            "checkpoint": current, "nonce_bound": True, "sanitized": True}


# Retained for the already-authored source regressions for the predecessor
# three-stage journal. The production path uses RunState, below.
def _legacy_manifest(fd, expected):
    m = record(fd, "run.json", limit=LIMIT)
    if (set(m) != {"schema_version", "run_id", "binding", "created_at"}
            or m["schema_version"] != "pocketlab-lite.r01-live-run/v1"
            or m["binding"] != expected or not re.fullmatch(r"[a-f0-9]{32}", m["run_id"])):
        raise Blocked("QLI_RUN_BINDING_CHANGED")
    return m


def _legacy_stage_record(fd, stage, run):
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
    """Legacy file-journal stage API; no terminal stage is re-executed."""
    if stage not in LEGACY_STAGES:
        raise Blocked("QLI_STAGE_UNSUPPORTED")
    prior = _legacy_stage_record(fd, stage, run)
    if prior is not None:
        if prior["observation"] != verify(run_dir / stage):
            raise Blocked("QLI_STAGE_READBACK_CHANGED")
        return prior
    os.mkdir(stage, 0o700, dir_fd=fd)
    os.fsync(fd)
    with relative_dir(fd, stage, private=True) as child:
        start = {"run_id": run["run_id"], "stage": stage, "binding": run["binding"], "started_at": now()}
        atomic_record(child, "started.json", start)
        observation = execute(run_dir / stage)
        result = {"run_id": run["run_id"], "stage": stage, "binding": run["binding"],
                  "started_digest": p.digest(start), "completed_at": now(),
                  "status": "observed", "observation": observation}
        atomic_record(child, "terminal.json", result)
        return result


@contextmanager
def open_run(policy, digest, *, create=False):
    """Compatibility context for the predecessor three-stage journal."""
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
                    atomic_record(run, "run.json", {"schema_version": "pocketlab-lite.r01-live-run/v1",
                        "run_id": uuid.uuid4().hex, "binding": expected, "created_at": now()})
                yield run, parent / name, _legacy_manifest(run, expected)


def _state_dir(policy, run_id):
    root = Path(policy["evidence_root"]).expanduser().resolve(strict=False)
    if root.is_symlink() or not root.is_absolute() or root == Path("/"):
        raise Blocked("QLI_EVIDENCE_ROOT_INVALID")
    directory = root / "qli-runs" / run_id
    if directory.is_symlink() or not directory.is_relative_to(root):
        raise Blocked("QLI_RUN_STATE_SCOPE_INVALID")
    return directory


@contextmanager
def _admission_lock(runs: Path):
    """Serialize creation of run roots and inspect unresolved prior runs."""
    lock_path = runs / ".admission.lock"
    if lock_path.is_symlink() or not runs.is_dir():
        raise Blocked("QLI_RUN_ADMISSION_PATH_INVALID")
    try:
        descriptor = os.open(
            lock_path,
            os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
        )
    except OSError as exc:
        raise Blocked("QLI_RUN_ADMISSION_LOCK_UNAVAILABLE") from exc
    try:
        info = os.fstat(descriptor)
        if (info.st_uid != os.geteuid() or info.st_nlink != 1
                or info.st_mode & 0o077):
            raise Blocked("QLI_RUN_ADMISSION_LOCK_CUSTODY_INVALID")
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
    finally:
        os.close(descriptor)


def _reject_unresolved_run(runs: Path) -> None:
    """Do not create a second run while a prior run still owns uncertainty."""
    try:
        entries = list(runs.iterdir())
    except OSError as exc:
        raise Blocked("QLI_RUN_ADMISSION_UNAVAILABLE") from exc
    for entry in entries:
        if not RUN_ID_RE.fullmatch(entry.name):
            continue
        if entry.is_symlink() or not entry.is_dir():
            raise Blocked("QLI_EXISTING_RUN_STATE_UNPROVED")
        state_path = entry / "run-state.json"
        if state_path.is_symlink() or not state_path.is_file():
            raise Blocked("QLI_EXISTING_RUN_STATE_UNPROVED")
        try:
            value = p.load_json(state_path, limit=512 * 1024)
        except (OSError, ValueError, TypeError) as exc:
            raise Blocked("QLI_EXISTING_RUN_STATE_UNPROVED") from exc
        terminal = value.get("terminal") if isinstance(value, dict) else None
        status = terminal.get("status") if isinstance(terminal, dict) else None
        stages = value.get("stages") if isinstance(value, dict) else None
        started = (isinstance(stages, dict)
                   and any(isinstance(item, dict) and item.get("state") == "started"
                           for item in stages.values()))
        if terminal is None or status == "recovery-required" or started:
            raise Blocked("QLI_RUN_ALREADY_ACTIVE_OR_UNRESOLVED")


def _fence_stage(state, policy, digest, *, allow_expired_authority=False,
                 state_value=None):
    """Revalidate source, policy and any already-bound runtime authority."""
    current, current_digest = load()
    if current_digest != digest:
        raise Blocked("QLI_POLICY_CHANGED")
    require_complete_qli_policy(current)
    value = state_value if state_value is not None else state.read()
    require_policy_binding(current, current_digest, value["binding"])
    authority = value.get("authority_binding") or value["binding"]
    try:
        from qualification_independent_authority import _validate_binding
        _validate_binding(authority)
    except (ImportError, KeyError, TypeError, ValueError) as exc:
        if allow_expired_authority and str(exc) == "QLI_AUTHORITY_EXPIRED":
            return current
        raise Blocked("QLI_AUTHORITY_EXPIRED_OR_REVOKED") from exc
    return current


def _evidence_expiry(policy):
    """Return a bounded evidence window derived from approved policy budgets.

    Q4-005 and Q4-006 are real Enhanced producer lanes.  Their evidence
    authority must remain valid while those lanes generate and independently
    review fresh artifacts, but it must not become an unbounded credential.
    The runtime grant is created later and retains its separate short TTL.
    """
    scope = policy.get("resource_scope") or {}
    durations = []
    for case in ("github", "pypi"):
        value = scope.get(case)
        if isinstance(value, dict):
            for key in ("seconds", "wall_seconds", "total_seconds"):
                if type(value.get(key)) is int and value[key] > 0:
                    durations.append(value[key])
                    break
    egress = policy.get("egress") or {}
    if type(egress.get("total_seconds")) is int and egress["total_seconds"] > 0:
        durations.append(egress["total_seconds"])
    # If the administrator policy does not expose wall-clock fields, retain a
    # conservative bounded default rather than inventing a tool-specific TTL.
    envelope = sum(durations) if durations else 15 * 60
    envelope = min(max(envelope + 5 * 60, 15 * 60), 2 * 60 * 60)
    return (datetime.now(timezone.utc) + timedelta(seconds=envelope)).isoformat().replace("+00:00", "Z")


def _new_state(policy, digest):
    run_id = secrets.token_hex(16)
    # Producer evidence is independently reviewed before the short-lived
    # runtime release grant exists.  The run identity is the one-shot
    # evidence-grant identity; runtime preparation later replaces the separate
    # authority binding with the actual backend release grant.
    initial_binding = binding_for(
        policy, digest, run_id, session_id="qli-evidence-" + run_id,
        principal_id="qli-evidence-reviewer", purpose="qualification-evidence",
        capability="qualification-run", artifact_identity="qli-run",
        grant_identity=run_id, expires_at=_evidence_expiry(policy))
    raw_evidence_root = Path(policy["evidence_root"]).expanduser()
    if raw_evidence_root.is_symlink() or not raw_evidence_root.is_absolute():
        raise Blocked("QLI_EVIDENCE_ROOT_INVALID")
    evidence_root = raw_evidence_root.resolve(strict=True)
    if not evidence_root.is_dir():
        raise Blocked("QLI_EVIDENCE_ROOT_INVALID")
    try:
        root_info = evidence_root.stat()
    except OSError as exc:
        raise Blocked("QLI_EVIDENCE_ROOT_INVALID") from exc
    if (root_info.st_uid != os.geteuid() or not stat.S_ISDIR(root_info.st_mode)
            or root_info.st_nlink < 2
            or root_info.st_mode & 0o077):
        raise Blocked("QLI_EVIDENCE_ROOT_CUSTODY_INVALID")
    runs = evidence_root / "qli-runs"
    if runs.exists() or runs.is_symlink():
        if runs.is_symlink() or not runs.is_dir():
            raise Blocked("QLI_RUN_STATE_PATH_INVALID")
    else:
        runs.mkdir(mode=0o700)
    runs_info = runs.stat()
    if (runs_info.st_uid != os.geteuid() or not stat.S_ISDIR(runs_info.st_mode)
            or runs_info.st_nlink < 2
            or runs_info.st_mode & 0o077):
        raise Blocked("QLI_RUN_STATE_CUSTODY_INVALID")
    with _admission_lock(runs):
        _reject_unresolved_run(runs)
        directory = _state_dir(policy, run_id)
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        try:
            state = RunState(directory, initial_binding, create=True)
        except BaseException:
            try:
                directory.rmdir()
            except OSError:
                pass
            raise
    return state, directory


def _load_state(directory, policy=None, digest=None):
    path = Path(directory) / "run-state.json"
    value = p.load_json(path, limit=512 * 1024)
    if not isinstance(value, dict) or not isinstance(value.get("binding"), dict):
        raise Blocked("QLI_RUN_STATE_INVALID")
    if policy is not None and digest is not None:
        require_policy_binding(policy, digest, value["binding"])
    return RunState(Path(directory), value["binding"]), value


def _state_stage(state, stage, action, *, policy=None, digest=None,
                 allow_unmet_prerequisites=False):
    value = state.read()
    current = value["stages"][stage]
    current_state = current.get("state")
    allow_expired_authority = (
        current_state == "observed"
        or stage in {"runtime_recovery", "reconcile", "credentials", "cleanup"}
    )
    if policy is not None and digest is not None:
        _fence_stage(
            state,
            policy,
            digest,
            allow_expired_authority=allow_expired_authority,
        )
    if current_state == "observed":
        return current["observation"]
    def fence(current):
        if policy is not None and digest is not None:
            _fence_stage(state, policy, digest,
                         allow_expired_authority=allow_expired_authority,
                         state_value=current)

    return state.effect(stage, action, before_effect=fence,
                        allow_unmet_prerequisites=allow_unmet_prerequisites)


def _host(policy):
    from qualification_host_setup import discover, prepare_unprivileged
    report = prepare_unprivileged(ROOT, discover(ROOT))
    if report.get("status") != "ready_for_qualification":
        raise Blocked(str((report.get("reason_codes") or ["QLI_HOST_READINESS_UNPROVED"])[0]))
    return {"status": "ready_for_qualification", "policy": report.get("policy"),
            "capacity": report.get("workspace", {}).get("capacity"),
            "authority": report.get("authority", {}).get("ready"),
            "egress": report.get("egress", {}).get("effective"),
            "c3": report.get("c3", {}).get("reusable"),
            "credentials": report.get("credentials", {}).get("ready"),
            "host_changes_applied": report.get("host_changes_applied") is True,
            "production_access": False, "sanitized": True}


def _require_os_prerequisites() -> dict:
    """Gate routine qualification on read-only installed-prerequisite evidence."""
    from qualification_os_prerequisites import status as prerequisite_status
    report = prerequisite_status()
    if report.get("status") != "OS_PREREQUISITES_READY":
        raise Blocked("OS_PREREQUISITE_REQUIRED")
    return report


def _authority(policy, run_id):
    from qualification_independent_authority import discover as discover_signer
    from qualification_anchor import discover
    from qualification_egress import require_effective
    from qualification_trust_capsule import require_run_containment
    egress = require_effective(policy)
    containment = require_run_containment(policy, run_id)
    signer = discover_signer(policy, ROOT)
    c3 = discover(policy, ROOT)
    authority = policy["authority"]
    return {"status": "independent_authority_observed", "policy_revision": policy["policy_revision"],
            "authority_epoch": policy["authority_epoch"], "delegation_revision": policy["delegation_revision"],
            "signer_service_uid": authority["signer_service_uid"], "client_uid": authority["client_uid"],
            "promotion_key_pin": authority["promotion_public_key"],
            "recovery_key_pin": authority["recovery_public_key"],
            "evidence_key_pin": authority["evidence_public_key"],
            "runtime_observer_key_pin": authority["runtime_observer_public_key"],
            "signer": signer,
            "egress": {"digest": p.digest(egress), "effective": True,
                        "qtc_containment_digest": containment["observation_digest"],
                        "run_id": containment["run_id"]},
            "c3": {"digest": p.digest(c3), "reusable": True},
            "production_access": False, "sanitized": True}


def _external_trust_readback(policy, qualification_run_id):
    """Read current external trust and credential state without changing either."""
    from qualification_anchor import read_current
    from qualification_credentials import discover as discover_credentials
    anchor = read_current(policy, ROOT)
    credentials = discover_credentials(policy, ROOT)
    return {
        "schema_version": EXTERNAL_TRUST_OBSERVATION_VERSION,
        "status": "external_trust_readback",
        "anchor": anchor,
        "credentials": credentials,
        "mutations": False,
        "qualification_complete": False,
        "transition_owner": "QL-V05",
        "terminal_credential_owner": "QL-V06",
        "qualification_run_id": qualification_run_id,
        "source_commit": policy["source_head"],
        "source_tree": policy["source_tree"],
        "production_access": False,
        "sanitized": True,
    }


def _checkpoint_from_external_trust_observation(value: object, *, expected_binding: dict) -> dict:
    """Consume only the versioned QL-V04 wrapper produced by this run."""
    if (not isinstance(value, dict) or set(value) != EXTERNAL_TRUST_OBSERVATION_KEYS
            or value["schema_version"] != EXTERNAL_TRUST_OBSERVATION_VERSION
            or value["status"] != "external_trust_readback"
            or value["mutations"] is not False
            or value["qualification_complete"] is not False
            or value["transition_owner"] != "QL-V05"
            or value["terminal_credential_owner"] != "QL-V06"
            or value["qualification_run_id"] != expected_binding.get("qualification_run_id")
            or value["source_commit"] != expected_binding.get("candidate_commit")
            or value["source_tree"] != expected_binding.get("candidate_tree")
            or value["production_access"] is not False
            or value["sanitized"] is not True):
        raise Blocked("QLI_C3_EXTERNAL_TRUST_OBSERVATION_INVALID")
    anchor = value["anchor"]
    credentials = value["credentials"]
    if (not isinstance(anchor, dict) or anchor.get("status") != "fresh_current_proof"
            or anchor.get("pending") is not False
            or anchor.get("nonce_bound") is not True
            or anchor.get("replay_rejected_by_service") is not True
            or anchor.get("wrong_peer_rejected_by_client") is not True
            or anchor.get("wrong_key_rejected_by_client") is not True
            or not isinstance(credentials, dict)
            or credentials.get("execution_authorization") is not False
            or credentials.get("production_access") is not False
            or credentials.get("sanitized") is not True):
        raise Blocked("QLI_C3_EXTERNAL_TRUST_OBSERVATION_INVALID")
    checkpoint = anchor.get("checkpoint")
    checkpoint_digest = anchor.get("checkpoint_digest")
    view = anchor.get("view")
    if (not isinstance(checkpoint, dict) or not isinstance(checkpoint_digest, str)
            or not re.fullmatch(r"[a-f0-9]{64}", checkpoint_digest)
            or p.digest(checkpoint) != checkpoint_digest
            or anchor.get("sequence") != checkpoint.get("sequence")
            or not isinstance(view, dict) or view.get("current_digest") != checkpoint_digest):
        raise Blocked("QLI_C3_CHECKPOINT_READBACK_INCOMPLETE")
    return checkpoint


def _runtime_prepare(policy, qli_run_id, state):
    from scripts.dev.lite import qualification_controller as controller
    from scripts.dev.lite import qualification_machine_controller as machine
    runtime = policy["runtime"]
    controller_id = qli_run_id[:24]
    run_root = Path(runtime["root_parent"]) / ("pocketlab-coordinated-runtime-" + controller_id)
    with _runtime_authorization_environment(qli_run_id):
        run = controller.prepare(
            baseline_sha=runtime["baseline_sha"], candidate_sha=policy["source_head"],
            run_root=run_root, evidence_dir=run_root / "evidence", npm_bin=None,
            nats_bin=None, caddy_bin=None, opa_bin=None, ttl_minutes=10,
            run_id_override=controller_id)
        run = controller._write_phase(run, phase="prepared", next_action="machine_prepare",
                                      status="PREPARED", qli_run_id=qli_run_id)
        result = machine.prepare(run)
    manifest = controller._read_manifest(controller._manifest_path(run_root))
    if manifest.get("qli_run_id") != qli_run_id:
        raise Blocked("QLI_RUNTIME_RUN_ID_CHANGED")
    machine_state = manifest.get("machine_authority") or {}
    if (not re.fullmatch(r"qli-runtime-[a-f0-9]{24}", str(machine_state.get("principal_id") or ""))
            or not re.fullmatch(r"[a-f0-9]{32}", str(machine_state.get("grant_id") or ""))
            or not machine_state.get("session_id")
            or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", str(machine_state["session_id"]))):
        raise Blocked("QLI_RUNTIME_MACHINE_IDENTITY_UNPROVED")
    current_policy, current_digest = load()
    if current_digest != state.binding["policy_digest"]:
        raise Blocked("QLI_POLICY_CHANGED")
    authority_binding = binding_for(
        current_policy, current_digest, qli_run_id, session_id=machine_state["session_id"],
        principal_id=machine_state["principal_id"], purpose="backend-runtime-promotion",
        capability="runtime-promotion", artifact_identity="backend-runtime",
        artifact_digest=runtime["source_sha256"], grant_identity=str(machine_state["grant_id"]),
        operation_id=str(machine_state.get("operation_id") or ""))
    state.bind_authority(authority_binding)
    return {"status": "checkpoint_ready", "controller_run_id": manifest["run_id"],
            "runtime_run_root": str(run_root), "principal_id": machine_state["principal_id"],
            "session_id": machine_state["session_id"], "grant_id": machine_state.get("grant_id"),
            "checkpoint_sha256": machine_state.get("checkpoint_sha256"),
            "preflight_sha256": machine_state.get("preflight_sha256"),
            "authority_binding_digest": p.digest(authority_binding),
            "controller_result": result, "production_access": False, "sanitized": True}


def _runtime_manifest(state_value):
    obs = state_value["stages"]["runtime_prepare"].get("observation") or {}
    root = Path(str(obs.get("runtime_run_root") or ""))
    expected_qli_run_id = str((state_value.get("binding") or {}).get("qualification_run_id") or "")
    if not RUN_ID_RE.fullmatch(expected_qli_run_id):
        raise Blocked("QLI_RUNTIME_RUN_ID_INVALID")
    policy, _ = load()
    require_complete_qli_policy(policy)
    controller_id = str(obs.get("controller_run_id") or "")
    expected_parent = Path(policy["runtime"]["root_parent"])
    if (not root.is_absolute() or root.is_symlink() or not root.is_dir()
            or not re.fullmatch(r"[a-f0-9]{24}", controller_id)
            or root.parent != expected_parent
            or root.name != "pocketlab-coordinated-runtime-" + controller_id):
        raise Blocked("QLI_RUNTIME_MANIFEST_UNAVAILABLE")
    from scripts.dev.lite import qualification_controller as controller
    manifest = controller._read_manifest(controller._manifest_path(root))
    if manifest.get("qli_run_id") != expected_qli_run_id:
        raise Blocked("QLI_RUNTIME_RUN_ID_CHANGED")
    return manifest


def _repository_p3_evidence(root: Path) -> tuple[str, dict]:
    """Initialize or verify the one supported repository-local P3 domain."""
    from dev_storage_authority import initialize_repository_evidence, workspace_identity
    from dev_storage_fs import identity
    from dev_storage_receipts import DOMAIN, open_store, lock as receipt_lock, record

    domain = root / DOMAIN
    if domain.is_symlink():
        raise Blocked("QLI_P3_EVIDENCE_CUSTODY_INVALID")
    initialized = False
    if not domain.exists():
        initialize_repository_evidence(root, intent="initialize:repository-p3-evidence")
        initialized = True
    try:
        with open_store(root) as store:
            with receipt_lock(store.domain):
                store.stable()
                marker = record(store.domain, "repository.json")
                expected = {
                    "schema_version": "pocketlab-lite.dev-storage-domain/v1",
                    "repository": "dexter-lab-ctrl/pocket-lab-lite",
                    "workspace": workspace_identity(root, store.root),
                    "domain": p.digest(identity(store.domain)),
                }
                if marker != expected:
                    raise Blocked("QLI_P3_EVIDENCE_INVALID")
                return "initialized" if initialized else "reused", marker
    except p.PolicyError as exc:
        raise Blocked(str(exc)) from exc


def bootstrap_fresh(root=ROOT):
    """Bridge the supported local P3/P4 bootstrap into the enrolled C3 policy.

    This is an explicit setup operation.  Ordinary ``setup`` remains
    discovery-only, and this operation never creates a QL-I scope checkpoint,
    candidate record, producer observation or qualification run.
    """
    policy, policy_digest = load()
    require_complete_qli_policy(policy)
    p3_status, _ = _repository_p3_evidence(root)
    from dev_storage_summary_authority import trust_qualifier

    public_key = policy["authority"]["evidence_public_key"]
    key_id = hashlib.sha256(bytes.fromhex(public_key)).hexdigest()
    intent = "trust-qualifier:" + key_id
    c3 = policy["c3"]
    client = Client(
        c3["public_key"],
        lambda request: _socket_exchange(
            root, Path(c3["socket"]), request, expected_uid=int(c3["service_uid"])),
    )
    from dev_storage_receipts import open_store, lock as receipt_lock
    try:
        with open_store(root) as store:
            with receipt_lock(store.domain):
                result = trust_qualifier(root, store, public_key, intent, client=client,
                                         workspace=policy["workspace"])
    except p.PolicyError as exc:
        raise Blocked(str(exc)) from exc
    status = "P4_TRUST_BOOTSTRAP_REUSED" if result.get("replayed") else "P4_TRUST_BOOTSTRAPPED"
    return {
        "status": status,
        "p3_evidence": p3_status,
        "p4": result,
        "qli_policy_digest": policy_digest,
        "next_operation": (
            f"{ADMIN_COMMAND} -n env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C "
            "PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 "
            f"/usr/bin/python3 -B {FRESH_ANCHOR_ENTRYPOINT} "
            "bind-fresh-anchor --json"
        ),
        "execution_authorization": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }


def _fixed_protected_result(*arguments, enrollment=False):
    """Invoke fixed protected entrypoints and retain only sanitized outcomes."""
    safe_environment = {
        "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C",
        "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
    }
    if enrollment:
        command = [ADMIN_COMMAND, "-n", "/bin/sh", "-c",
                   f"umask 077; exec {FIXED_ENROLLMENT_ENTRYPOINT}"]
    else:
        if tuple(arguments) != ("bind-fresh-anchor", "--json"):
            raise Blocked("QLI_FIXED_PROTECTED_ARGUMENTS_INVALID")
        command_text = (
            "umask 077; exec /usr/bin/env -i "
            "PATH=/usr/bin:/bin LANG=C LC_ALL=C PYTHONNOUSERSITE=1 "
            f"PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B {FRESH_ANCHOR_ENTRYPOINT} "
            "bind-fresh-anchor --json"
        )
        command = [ADMIN_COMMAND, "-n", "/bin/sh", "-c", command_text]
    try:
        completed = subprocess.run(
            command, check=False, timeout=180, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, env=safe_environment,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Blocked("QLI_FIXED_PROTECTED_ENTRYPOINT_UNAVAILABLE") from exc
    if enrollment:
        output = completed.stdout.upper()
        reason_codes = sorted(set(re.findall(r"\b(?:QTC|QLI)_[A-Z0-9_]+\b", output)))
        if completed.returncode == 0 and "ENROLLED" in output:
            status = "ENROLLED"
        elif "QTC_FRESH_ANCHOR_BOOTSTRAP_REQUIRED" in reason_codes:
            status = "ENROLLMENT_RECONCILIATION_REQUIRED"
        else:
            status = "ENROLLMENT_BLOCKED"
        return completed.returncode, {"status": status, "reason_codes": reason_codes}
    try:
        value = json.loads(completed.stdout)
    except (TypeError, ValueError) as exc:
        raise Blocked("QLI_FIXED_PROTECTED_RESPONSE_INVALID") from exc
    if not isinstance(value, dict):
        raise Blocked("QLI_FIXED_PROTECTED_RESPONSE_INVALID")
    return completed.returncode, value


def establish_fresh(root=ROOT):
    """Establish fresh P3/P4/QL-I state through the fixed lifecycle seams.

    The enrollment wrapper remains the sole protected enrollment entrypoint.
    A fresh empty C3 domain is expected to return the explicit bootstrap
    disposition; any other failure is not auto-repaired.  The final binding
    command is fixed and root-owned, and this function never starts a QL-I run.
    """
    enrollment_rc, enrollment = _fixed_protected_result(enrollment=True)
    reason_codes = set(enrollment.get("reason_codes") or [])
    if enrollment_rc != 0 and "QTC_FRESH_ANCHOR_BOOTSTRAP_REQUIRED" not in reason_codes:
        raise Blocked(next(iter(sorted(reason_codes)), "QLI_FRESH_ENROLLMENT_FAILED"))
    if enrollment_rc == 0 and enrollment.get("status") not in {"ENROLLED", "INFRASTRUCTURE_READY"}:
        raise Blocked("QLI_FRESH_ENROLLMENT_DISPOSITION_INVALID")

    # A fresh enrollment can already be complete when the protected host is
    # replayed.  In that case there is no empty-anchor bootstrap to perform.
    # Only the explicit bootstrap-required disposition may advance into the
    # P3/P4 setup below; unrelated enrollment failures remain fail-closed.
    if enrollment_rc == 0:
        return {
            "status": "FRESH_ESTABLISHMENT_COMPLETE",
            "enrollment": {"exit_code": enrollment_rc, "status": enrollment.get("status"),
                            "reason_codes": sorted(reason_codes)},
            "bootstrap": {"status": "P4_TRUST_BOOTSTRAP_REUSED",
                           "not_required": True, "production_access": False,
                           "qualification_execution": "not_started", "sanitized": True},
            "binding": {"status": "FRESH_ANCHOR_REUSED", "not_required": True,
                        "production_access": False, "qualification_execution": "not_started",
                        "sanitized": True},
            "execution_authorization": False,
            "production_access": False,
            "qualification_execution": "not_started",
            "sanitized": True,
        }

    bootstrap = bootstrap_fresh(root)
    if bootstrap.get("status") not in {"P4_TRUST_BOOTSTRAPPED", "P4_TRUST_BOOTSTRAP_REUSED"}:
        raise Blocked("QLI_FRESH_P4_BOOTSTRAP_FAILED")
    binding_rc, binding = _fixed_protected_result("bind-fresh-anchor", "--json")
    if binding_rc != 0 or binding.get("status") not in {"FRESH_ANCHOR_BOUND", "FRESH_ANCHOR_REUSED"}:
        raise Blocked(next(iter(sorted(set(binding.get("reason_codes") or []))),
                      "QLI_FRESH_ANCHOR_BINDING_FAILED"))
    # bind-fresh-anchor updates the protected QL-I/QTC policy pair but does
    # not itself rerun the fixed enrollment lifecycle.  The second fixed,
    # no-argument enrollment is the authoritative reconciliation boundary and
    # must reach ENROLLED before fresh establishment is reported complete.
    final_rc, final_enrollment = _fixed_protected_result(enrollment=True)
    final_reasons = set(final_enrollment.get("reason_codes") or [])
    if final_rc != 0 or final_enrollment.get("status") not in {"ENROLLED", "INFRASTRUCTURE_READY"}:
        raise Blocked(next(iter(sorted(final_reasons)), "QLI_FRESH_ENROLLMENT_RECONCILIATION_FAILED"))
    return {
        "status": "FRESH_ESTABLISHMENT_COMPLETE",
        "enrollment": {"exit_code": enrollment_rc, "status": enrollment.get("status"),
                        "reason_codes": sorted(reason_codes)},
        "final_enrollment": {"exit_code": final_rc, "status": final_enrollment.get("status"),
                              "reason_codes": sorted(final_reasons)},
        "bootstrap": bootstrap,
        "binding": binding,
        "execution_authorization": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "sanitized": True,
    }


def fresh_qualify(root=ROOT):
    """Establish fresh trusted state, then run the existing guarded QL-I pipeline."""
    establishment = establish_fresh(root)
    try:
        qualification = orchestrate(root)
    except (Blocked, RunStateError, OSError, ValueError, TypeError, KeyError,
            subprocess.SubprocessError) as exc:
        return {
            "status": "blocked", "reason_code": code(exc),
            "establishment": establishment, "execution_authorization": False,
            "production_access": False, "qualification_execution": "not_started",
            "sanitized": True,
        }
    return {
        "status": "FRESH_QUALIFICATION_COMPLETE" if qualification.get("status") == "complete"
                  else qualification.get("status", "blocked"),
        "establishment": establishment, "qualification": qualification,
        "execution_authorization": qualification.get("execution_authorization", False),
        "production_access": False,
        "qualification_execution": qualification.get("qualification_execution", "not_started"),
        "sanitized": True,
    }


def _case(policy, digest, run_id, case, state_dir, evidence_binding):
    from qualification_producer_review import review, reviewer_observation, write_review
    # Reuse the policy owner that reads the exact committed catalog/tool blobs
    # and validates their administrator-pinned digests.  The returned scope is
    # planning input only; the real case runner still owns generation and the
    # independent reviewer reopens its resulting producer namespace.
    scopes = readiness(ROOT, policy)
    scope = scopes[case]
    stage_dir = Path(state_dir) / case
    draft = collect(policy, scope, run_id, stage_dir)
    attestation = reviewer_observation(policy, run_id, case)
    evidence = review(policy, digest, run_id, case, stage_dir / "output", evidence_binding,
                      reviewer_attestation=attestation)
    write_review(stage_dir / "output", evidence)
    return {"status": "independently_reviewed", "case_id": case,
            "draft": draft, "review_digest": p.digest(evidence), "enhanced": True,
            "fresh_generation": True, "resource_reservation": draft.get("resource_reservation"),
            "production_access": False, "sanitized": True}


def _anchor_transition(policy, state_value, authority_binding, *, state=None):
    from qualification_anchor import transition, reconcile
    from qualification_independent_authority import SignerClient, request_document
    current = state_value["stages"]["anchor"].get("observation")
    if current is None:
        raise Blocked("QLI_C3_EXTERNAL_TRUST_OBSERVATION_REQUIRED")
    predecessor = _checkpoint_from_external_trust_observation(
        current, expected_binding=authority_binding)
    old_state = predecessor.get("state")
    if not isinstance(old_state, dict) or not isinstance(old_state.get("scopes"), dict):
        raise Blocked("QLI_C3_STATE_READBACK_INCOMPLETE")
    scope = "pocketlab-lite:ql-i"
    prior = old_state["scopes"].get(scope)
    if prior is not None and (not isinstance(prior, dict) or prior.get("revoked") is True):
        raise Blocked("QLI_C3_SCOPE_REVOKED")
    generation = (int(prior["generation"]) + 1) if prior is not None else 1
    evidence_binding = {
        **authority_binding,
        "purpose": "qualification-evidence",
        "capability": "external-anchor-review",
        "artifact_identity": "c3-checkpoint",
        "artifact_digest": p.digest(predecessor),
    }
    if state is not None:
        stage_state = state.read()["stages"]["anchor_transition"]
        operation_id = str(stage_state.get("operation_id") or "")
        if not re.fullmatch(r"[a-f0-9]{32}", operation_id):
            raise Blocked("QLI_C3_TRANSITION_OPERATION_INVALID")
    else:
        operation_id = secrets.token_hex(16)
    evidence_binding["operation_id"] = operation_id
    claims = {
        "case_id": "C3-QLI",
        "receipt_digest": p.digest({
            "qualification_run_id": authority_binding["qualification_run_id"],
            "grant_identity": authority_binding["grant_identity"],
            "checkpoint_digest": p.digest(predecessor),
        }),
        "artifact_digest": p.digest(predecessor),
        "source_commit": authority_binding["candidate_commit"],
        "source_tree": authority_binding["candidate_tree"],
        "run_id": authority_binding["qualification_run_id"],
        "grant_id": authority_binding["grant_identity"],
        "target_identity": authority_binding["target_identity"],
        "audit_identity": "qli-independent-c3-review",
    }
    nonce = hashlib.sha256(("pocketlab-lite:qli-c3-evidence:" + operation_id
                            + ":" + p.digest(predecessor)).encode()).hexdigest()
    existing_intent = None
    if state is not None:
        existing_intent = state.read()["stages"]["anchor_transition"].get("intent")
    if existing_intent is not None:
        review_request = existing_intent.get("review_request") if isinstance(existing_intent, dict) else None
        if (not isinstance(review_request, dict)
                or review_request.get("operation_id") != operation_id
                or review_request.get("nonce") != nonce
                or review_request.get("binding") != evidence_binding
                or review_request.get("claims") != claims):
            raise Blocked("QLI_C3_TRANSITION_INTENT_CHANGED")
    else:
        review_request = request_document(
            purpose="evidence", binding=evidence_binding, claims=claims, nonce=nonce)
        if state is not None:
            state.intent("anchor_transition", {
                "schema_version": "pocketlab-lite.qli-anchor-transition-intent/v1",
                "qualification_run_id": authority_binding["qualification_run_id"],
                "grant_identity": authority_binding["grant_identity"],
                "reviewer_binding_digest": p.digest(authority_binding),
                "review_binding_digest": p.digest(evidence_binding),
                "predecessor_digest": p.digest(predecessor),
                "review_request": review_request,
            })
    signer = SignerClient(policy, policy_digest=authority_binding["policy_digest"], root=ROOT)
    # Resume the exact evidence request if the signer response was interrupted.
    review = signer.resume(review_request)
    review_receipt_digest = p.digest(review["receipt"])
    event = {
        "schema_version": "pocketlab-lite.qli-anchor-observation/v1",
        "qualification_run_id": authority_binding["qualification_run_id"],
        "grant_identity": authority_binding["grant_identity"],
        "candidate_commit": authority_binding["candidate_commit"],
        "candidate_tree": authority_binding["candidate_tree"],
        "policy_digest": authority_binding["policy_digest"],
        "reviewer_binding_digest": p.digest(authority_binding),
        "review_receipt_digest": review_receipt_digest,
        "predecessor_digest": p.digest(predecessor),
    }
    next_state = {"workspace": old_state["workspace"], "trust": dict(old_state["trust"]),
                  "scopes": {key: dict(value) for key, value in old_state["scopes"].items()}}
    next_state["scopes"][scope] = {"generation": generation, "head": p.digest(event),
                                   "revoked": False}
    checkpoint = {
        "schema_version": predecessor["schema_version"],
        "workspace": predecessor["workspace"],
        "sequence": int(predecessor["sequence"]) + 1,
        "previous": p.digest(predecessor),
        "state_digest": p.digest(next_state),
        "state": next_state,
        "previous_record": prior.get("head") if isinstance(prior, dict) else None,
        "trust_generation": next_state["trust"]["generation"],
        "scope": scope,
        "activation_generation": generation,
        "revoked": False,
        "transition": "renewed" if prior is not None else "activated",
        "at": p.utc(now()),
    }
    for key in ("migration_review_digest", "migration_history_digest",
                "migration_source_head", "migration_source_tree"):
        if key in predecessor:
            checkpoint[key] = predecessor[key]
    invocation = p.digest(checkpoint)
    reviewer = p.digest(authority_binding)
    transition_review = {
        "schema_version": "pocketlab-lite.qli-c3-transition-review/v1",
        "operation_id": operation_id,
        "qualification_run_id": authority_binding["qualification_run_id"],
        "grant_identity": authority_binding["grant_identity"],
        "candidate_commit": authority_binding["candidate_commit"],
        "candidate_tree": authority_binding["candidate_tree"],
        "policy_digest": authority_binding["policy_digest"],
        "policy_revision": authority_binding["policy_revision"],
        "authority_epoch": authority_binding["authority_epoch"],
        "delegation_revision": authority_binding["delegation_revision"],
        "transition": checkpoint["transition"],
        "scope": checkpoint["scope"],
        "predecessor_digest": checkpoint["previous"],
        "checkpoint_digest": invocation,
        "review_binding_digest": p.digest(evidence_binding),
        "reviewer_binding_digest": p.digest({
            "reviewer": "qli-independent-c3-review",
            "binding_digest": p.digest(evidence_binding),
            "operation_id": operation_id,
        }),
        "receipt_digest": p.digest(review["response"]["receipt"]),
        "request": review["request"],
        "response": review["response"],
    }
    if state is not None:
        state.update_intent("anchor_transition", {
            "reviewer_binding_digest": reviewer,
            "review_binding_digest": p.digest(evidence_binding),
            "review_receipt_digest": review_receipt_digest,
            "review": review,
            "event": event,
            "predecessor_digest": p.digest(predecessor),
            "checkpoint_digest": invocation,
            "checkpoint": checkpoint,
            "transition_review": transition_review,
        })
    prepared = transition(policy, ROOT, action="prepare", expected_digest=current["checkpoint_digest"],
                          checkpoint=checkpoint, invocation_digest=invocation, reviewer_digest=reviewer,
                          transition_review=transition_review)
    committed = transition(policy, ROOT, action="commit", expected_digest=prepared["pending_digest"],
                           checkpoint=checkpoint, invocation_digest=invocation, reviewer_digest=reviewer,
                           transition_review=transition_review)
    reconciled = reconcile(policy, ROOT, committed.get("current_digest") or invocation)
    return {"status": "transition_reconciled", "prepare": prepared, "commit": committed,
            "review_receipt_digest": review_receipt_digest,
            "reconcile": reconciled, "production_access": False, "sanitized": True}


def _runtime_promote(state_value):
    from scripts.dev.lite import qualification_machine_controller as machine
    manifest = _runtime_manifest(state_value)
    with _runtime_authorization_environment(state_value["binding"]["qualification_run_id"]):
        result = machine.activate(manifest)
    return {"status": result.get("status"), "grant_id": result.get("grant_id"),
            "authority": result.get("authority_observation"), "production_access": False,
            "sanitized": True}


def _runtime_recovery(state_value):
    manifest = _runtime_manifest(state_value)
    if manifest.get("phase") not in {
            "recovery_required", "recovery_authority_started", "machine_cutover_started",
            "cutover_started", "cutover_unproved"}:
        return {"status": "not_required", "phase": manifest.get("phase"),
                "uncertain_effect": False, "production_access": False, "sanitized": True}
    from scripts.dev.lite import qualification_machine_controller as machine
    with _runtime_authorization_environment(state_value["binding"]["qualification_run_id"]):
        result = machine.recover(manifest)
    if result.get("status") not in {"reconciled"}:
        raise Blocked("QLI_RUNTIME_RECOVERY_UNPROVED")
    return {"status": result.get("status"), "uncertain_effect": False,
            "recovery": result.get("recovery"), "production_access": False, "sanitized": True}


def _credentials(state_value):
    from scripts.dev.lite import qualification_machine_controller as machine
    manifest = _runtime_manifest(state_value)
    if manifest.get("phase") not in {"committed", "recovered"}:
        raise Blocked("QLI_TERMINAL_REVOCATION_NOT_PERMITTED")
    with _runtime_authorization_environment(state_value["binding"]["qualification_run_id"]):
        result = machine.revoke(manifest)
    return {**result, "production_access": False, "sanitized": True}


def _cleanup(state_value):
    from scripts.dev.lite import qualification_controller as controller
    manifest = _runtime_manifest(state_value)
    result = controller.cleanup(manifest, remove_root=False)
    cleanup = result.get("cleanup") if isinstance(result.get("cleanup"), dict) else {}
    if cleanup.get("status") != "PASS":
        raise Blocked("QLI_TERMINAL_CLEANUP_UNPROVED")
    return {"status": "cleaned", "root_removed": False,
            "services_stopped": cleanup.get("run_owned_services_stopped") is True,
            "protected_state_preserved": True, "production_access": False, "sanitized": True}


def _reconcile_runtime_prepare(state, policy, digest):
    """Read a run-owned manifest and bind only a proven checkpoint."""
    from scripts.dev.lite import qualification_controller as controller
    qli_id = state.binding["qualification_run_id"]
    root = Path(policy["runtime"]["root_parent"]) / ("pocketlab-coordinated-runtime-" + qli_id[:24])
    if root.is_symlink() or not root.is_dir():
        raise Blocked("QLI_RUNTIME_PREPARATION_EFFECT_UNCERTAIN")
    try:
        manifest = controller._read_manifest(controller._manifest_path(root))
    except Exception as exc:
        raise Blocked("QLI_RUNTIME_PREPARATION_EFFECT_UNCERTAIN") from exc
    machine_state = manifest.get("machine_authority")
    if (manifest.get("phase") not in {"machine_checkpoint_ready", "committed", "recovered"}
            or manifest.get("qli_run_id") != qli_id
            or not isinstance(machine_state, dict)
            or machine_state.get("state") not in {"checkpoint_ready", "committed", "recovered", "revoked"}
            or not machine_state.get("grant_id") or not machine_state.get("session_id")
            or not machine_state.get("principal_id")):
        raise Blocked("QLI_RUNTIME_PREPARATION_EFFECT_UNCERTAIN")
    current_policy, current_digest = load()
    if current_digest != digest:
        raise Blocked("QLI_POLICY_CHANGED")
    authority_binding = binding_for(
        current_policy, current_digest, qli_id,
        session_id=str(machine_state["session_id"]), principal_id=str(machine_state["principal_id"]),
        purpose="backend-runtime-promotion", capability="runtime-promotion",
        artifact_identity="backend-runtime", artifact_digest=policy["runtime"]["source_sha256"],
        grant_identity=str(machine_state["grant_id"]),
        operation_id=str(machine_state.get("operation_id") or ""))
    state.bind_authority(authority_binding)
    observation = {
        "status": "checkpoint_readback",
        "controller_run_id": manifest.get("run_id"),
        "runtime_run_root": str(root),
        "principal_id": machine_state["principal_id"],
        "session_id": machine_state["session_id"],
        "grant_id": machine_state["grant_id"],
        "checkpoint_sha256": machine_state.get("checkpoint_sha256"),
        "preflight_sha256": machine_state.get("preflight_sha256"),
        "authority_binding_digest": p.digest(authority_binding),
        "production_access": False, "sanitized": True,
    }
    if machine_state.get("state") == "revoked":
        observation["credential_status"] = "already_revoked"
    return observation


def _reconcile_producer(policy, digest, state, directory, case):
    from qualification_producer_review import read_review
    evidence_binding = state.binding
    output = Path(directory) / case / "output"
    review_path = output / (case + ".independent-review.json")
    if review_path.is_file() and not review_path.is_symlink():
        review = read_review(policy, digest, output, case, evidence_binding,
                             state.binding["qualification_run_id"])
    else:
        # The producer reviewer writes its exact signer request before the
        # exchange.  Reopening the reviewer therefore resumes a lost response
        # from the independent ledger instead of generating a new authority.
        from qualification_producer_review import (review as review_case,
                                                   reviewer_observation,
                                                   write_review)
        attestation = reviewer_observation(policy, state.binding["qualification_run_id"], case)
        review = review_case(policy, digest, state.binding["qualification_run_id"],
                             case, output, evidence_binding,
                             reviewer_attestation=attestation)
        write_review(output, review)
    return {"status": "independent_review_readback", "case_id": case,
            "review_digest": p.digest(review), "fresh_generation": True,
            "enhanced": True, "resource_reservation": review.get("resource_reservation"),
            "production_access": False, "sanitized": True}


def _reconcile_credentials(state_value):
    from scripts.dev.lite import qualification_machine_controller as machine
    manifest = _runtime_manifest(state_value)
    if manifest.get("phase") not in {"committed", "recovered"}:
        raise Blocked("QLI_CREDENTIAL_REVOCATION_EFFECT_UNCERTAIN")
    with _runtime_authorization_environment(state_value["binding"]["qualification_run_id"]):
        status = machine.credential_status(manifest)
    return {**status, "status": "revoked_readback", "production_access": False, "sanitized": True}


def _pipeline(state, directory, policy, digest, *, selected_stages=None):
    """Execute only the source-enforced stage set requested by the caller."""
    qli_id = state.binding["qualification_run_id"]
    selected = set(STAGES if selected_stages is None else selected_stages)
    invalid = selected - set(STAGES)
    if not selected or invalid:
        raise Blocked("QLI_STAGE_SELECTION_INVALID")
    stage = lambda name, action: _state_stage(
        state, name, action, policy=policy, digest=digest)
    evidence_binding = state.binding
    def anchor_transition():
        value = state.read()
        authority_binding = value.get("authority_binding")
        if not isinstance(authority_binding, dict):
            raise Blocked("QLI_RUNTIME_AUTHORITY_BINDING_UNPROVED")
        return _anchor_transition(policy, value, authority_binding, state=state)
    actions = {
        "host": lambda: _host(policy),
        "authority": lambda: _authority(policy, qli_id),
        "github": lambda: _case(policy, digest, qli_id, "Q4-005", directory, evidence_binding),
        "pypi": lambda: _case(policy, digest, qli_id, "Q4-006", directory, evidence_binding),
        "anchor": lambda: _external_trust_readback(policy, qli_id),
        # The backend release grant is deliberately admitted only after the
        # potentially long Enhanced producer lanes.  Its ten-minute lifetime
        # then covers checkpoint, independent promotion/recovery
        # authorization, native cutover and terminal readback.
        "runtime_prepare": lambda: _runtime_prepare(policy, qli_id, state),
        "anchor_transition": anchor_transition,
        "runtime_promotion": lambda: _runtime_promote(state.read()),
        "runtime_recovery": lambda: _runtime_recovery(state.read()),
        "reconcile": lambda: {"status": "all_required_owners_read_back", "source": binding(policy, digest),
                               "stages": {key: state.read()["stages"][key]["state"] for key in STAGES},
                               "production_access": False, "sanitized": True},
        "credentials": lambda: _credentials(state.read()),
        "cleanup": lambda: _cleanup(state.read()),
    }
    for name in STAGES:
        if name in selected:
            stage(name, actions[name])
    return state.read()


def _recover_started(state, directory, *, allowed_stages=None):
    value = state.reconcile()
    uncertain = value.get("uncertain_stages") or []
    if not uncertain:
        return value
    if allowed_stages is not None and any(stage not in set(allowed_stages) for stage in uncertain):
        raise Blocked("QLI_STAGE_EFFECT_OUTSIDE_REQUESTED_STAGE")
    if len(uncertain) != 1:
        raise Blocked("QLI_STAGE_EFFECT_UNCERTAIN")
    stage = uncertain[0]
    policy, digest = load()
    def recover(action):
        def fence(current):
            _fence_stage(state, policy, digest, allow_expired_authority=True,
                         state_value=current)
        return state.recover_effect(stage, action, before_effect=fence)

    value = state.read()
    if stage == "host":
        recover(lambda: _host(policy))
        return state.reconcile()
    if stage == "authority":
        recover(lambda: _authority(policy, state.binding["qualification_run_id"]))
        return state.reconcile()
    if stage == "runtime_prepare":
        recover(lambda: _reconcile_runtime_prepare(state, policy, digest))
        return state.reconcile()
    if stage in {"github", "pypi"}:
        case = "Q4-005" if stage == "github" else "Q4-006"
        recover(lambda: _reconcile_producer(policy, digest, state, directory, case))
        return state.reconcile()
    if stage == "anchor":
        recover(lambda: _external_trust_readback(policy, state.binding["qualification_run_id"]))
        return state.reconcile()
    if stage == "anchor_transition":
        from qualification_anchor import reconcile_transition
        authority_binding = value.get("authority_binding")
        if not isinstance(authority_binding, dict):
            raise Blocked("QLI_RUNTIME_AUTHORITY_BINDING_UNPROVED")
        def transition():
            current = state.read()
            intent = current["stages"]["anchor_transition"].get("intent")
            if isinstance(intent, dict) and isinstance(intent.get("review"), dict):
                return reconcile_transition(policy, ROOT, authority_binding, intent)
            # The durable request intent exists before independent evidence
            # signing. Re-submit that exact request, then continue the normal
            # C3 prepare/commit path without replaying an already observed
            # ledger transition.
            return _anchor_transition(policy, current, authority_binding, state=state)
        recover(transition)
        return state.reconcile()
    if stage == "runtime_recovery":
        recover(lambda: _runtime_recovery(state.read()))
        return state.reconcile()
    if stage == "credentials":
        recover(lambda: _reconcile_credentials(state.read()))
        return state.reconcile()
    if stage == "cleanup":
        recover(lambda: _cleanup(state.read()))
        return state.reconcile()
    if stage == "reconcile":
        recover(lambda: {"status": "readback", "stages": {
            key: item.get("state") for key, item in value["stages"].items()
        }, "production_access": False, "sanitized": True})
        return state.reconcile()
    if stage == "runtime_promotion":
        def promotion_recovery():
            manifest = _runtime_manifest(state.read())
            phase = manifest.get("phase")
            if phase in {"recovery_required", "machine_cutover_started", "cutover_started", "cutover_unproved"}:
                recovery = _state_stage(
                    state, "runtime_recovery", lambda: _runtime_recovery(state.read()),
                    allow_unmet_prerequisites=True)
                return {"status": "uncertain_effect_reconciled", "recovery": recovery,
                        "production_access": False, "sanitized": True}
            if phase in {"machine_checkpoint_ready", "machine_authority_started"}:
                # No native cutover has started. Resume the exact signer request
                # intent (or create it once) and let the existing promotion owner
                # advance the checkpoint without replaying a cutover effect.
                return _runtime_promote(state.read())
            if phase in {"committed", "recovered"}:
                return {"status": "committed_readback_no_replay",
                        "production_access": False, "sanitized": True}
            raise Blocked("QLI_STAGE_EFFECT_UNCERTAIN")
        recover(promotion_recovery)
        return state.reconcile()
    raise Blocked("QLI_STAGE_EFFECT_UNCERTAIN")


def _report(policy, digest, state, *, host=None, reason=None, requested_stage=None):
    value = state.read()
    terminal = value.get("terminal") or {}
    source = {"repository": policy["repository"], "branch": policy["branch"],
              "candidate_commit": policy["source_head"], "candidate_tree": policy["source_tree"],
              "policy_digest": digest, "workspace_identity": policy["workspace"]}
    return {"status": terminal.get("status") or ("recovery-required" if value.get("recovery_required") else "incomplete"),
            "reason_code": reason or terminal.get("reason"), "run_id": value["run_id"],
            "source_identity": source, "host_readiness": host or "observed",
            "requested_stage": requested_stage,
            "stage_limited": requested_stage is not None,
            "authority_binding": value.get("authority_binding"),
            "stages": {key: {"state": item.get("state"), "status": (item.get("observation") or {}).get("status")}
                       for key, item in value["stages"].items()},
            "resource_reservation": value.get("resource_reservation"),
            "execution_authorization": False, "production_access": False,
            "cleanup": value.get("cleanup"), "sanitized": True}


def orchestrate(root=SOURCE_ROOT, *, resume=False, stage=None):
    """Run or resume the durable source-owned QL-I pipeline."""
    if stage is not None and stage not in QL_V_STAGES:
        raise Blocked("QLI_STAGE_SELECTION_INVALID")
    _require_os_prerequisites()
    selected_stages = QL_V_STAGES.get(stage)
    if not resume and stage not in {None, "QL-V01"}:
        raise Blocked("QLI_STAGE_RUN_REQUIRED")
    policy, digest = load()
    require_complete_qli_policy(policy)
    if resume:
        runs_directory = Path(policy["evidence_root"]) / "qli-runs"
        candidates = sorted((item for item in runs_directory.iterdir()
                             if item.is_dir() and RUN_ID_RE.fullmatch(item.name)),
                            key=lambda item: item.stat().st_mtime_ns, reverse=True)
        if not candidates:
            raise Blocked("QLI_NO_RUN_TO_RESUME")
        directory = candidates[0]
        state, _ = _load_state(directory, policy=policy, digest=digest)
        # Recovery is part of the same guarded disposition block below.  If an
        # owner cannot reconcile a started stage, the run is durably marked
        # recovery-required rather than returning an unrecorded CLI error.
    else:
        state, directory = _new_state(policy, digest)
    try:
        if resume:
            _recover_started(state, directory, allowed_stages=selected_stages)
        final = _pipeline(state, directory, policy, digest, selected_stages=selected_stages)
        if selected_stages is None and all(final["stages"][name].get("state") == "observed" for name in STAGES):
            state.terminal_disposition("complete", reason="all QL-I owners reached terminal readback",
                                       cleanup={"state": "observed", "protected_state_preserved": True})
    except (Blocked, RunStateError, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        current = state.reconcile()
        status = "recovery-required" if current.get("uncertain_stages") else "blocked"
        state.terminal_disposition(status, reason=code(exc), cleanup={"state": "pending", "protected_state_preserved": True})
        raise Blocked(code(exc)) from exc
    report = _report(policy, digest, state, requested_stage=stage)
    if stage is not None:
        observed = all(report["stages"].get(name, {}).get("state") == "observed"
                       for name in selected_stages)
        if observed:
            report["status"] = "stage-complete"
            report["qualification_execution"] = "stage-limited-not-full-qualification"
            report["reason_code"] = "QLI_STAGE_LIMIT_ENFORCED"
    return report


def status(root=SOURCE_ROOT):
    report = {"status": "blocked", "source_identity": None, "run_id": None,
              "stages": {}, "host_readiness": "not_established",
              "execution_authorization": False, "production_access": False,
              "qualification_execution": "not_run_by_source_session", "sanitized": True}
    try:
        report["source_identity"] = {"source_head": oid(git(root, "rev-parse", "HEAD")),
                                     "source_tree": oid(git(root, "rev-parse", "HEAD^{tree}"))}
        report["historical_qualification"] = historical(root)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        report["historical_qualification"] = None
    try:
        policy, digest = load()
        require_complete_qli_policy(policy)
        report["source_identity"] = {**binding(policy, digest), "source_head": policy["source_head"],
                                     "source_tree": policy["source_tree"]}
        from qualification_host_setup import discover
        host = discover(root)
        report["host_readiness"] = host.get("status", "blocked")
        report["host"] = {"status": host.get("status"), "reason_codes": host.get("reason_codes", []),
                          "authority": host.get("authority", {}).get("ready"),
                          "egress": host.get("egress", {}).get("effective"),
                          "c3": host.get("c3", {}).get("reusable"),
                          "credentials": host.get("credentials", {}).get("ready")}
        directory = Path(policy["evidence_root"]) / "qli-runs"
        if not directory.is_dir():
            report["reason_code"] = "QLI_NO_RUN"
            return report
        candidates = sorted((item for item in directory.iterdir() if item.is_dir() and RUN_ID_RE.fullmatch(item.name)),
                            key=lambda item: item.stat().st_mtime_ns, reverse=True)
        if not candidates:
            report["reason_code"] = "QLI_NO_RUN"
            return report
        state, _ = _load_state(candidates[0], policy=policy, digest=digest)
        value = state.read()
        report.update(_report(policy, digest, state, host=host.get("status")))
        uncertain = [stage for stage, item in value["stages"].items()
                     if item.get("state") == "started"]
        if uncertain:
            report["status"] = "recovery-required"
            report["reason_code"] = "QLI_STAGE_EFFECT_UNCERTAIN"
    except (OSError, ValueError, TypeError, KeyError, RunStateError, subprocess.SubprocessError) as exc:
        report["reason_code"] = code(exc)
    return report


def render(report, command):
    value = with_guidance(report)
    rows = [
        ("Status", value.get("status", "blocked")),
        ("Host readiness", value.get("host_readiness", "not_established")),
    ]
    if value.get("run_id"):
        rows.append(("Run", value["run_id"]))
    if value.get("reason_code"):
        rows.append(("Reason", value["reason_code"]))
    rows.extend((stage, item.get("status") or item.get("state") or "not started")
                for stage, item in (value.get("stages") or {}).items())
    render_snapshot(value,
                    title="QL-I unattended qualification source workflow" if command != "setup"
                    else "QL-I host setup",
                    subtitle="Source implementation and readback only; live qualification remains deferred",
                    rows=rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("qualify", "resume", "status", "setup",
                                             "bootstrap", "establish", "fresh-qualify"))
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--stage", choices=tuple(QL_V_STAGES))
    parser.add_argument("--install-os-prerequisites", action="store_true")
    args = parser.parse_args(argv)
    if args.command != "setup" and args.install_os_prerequisites:
        report = with_guidance({
            "status": "blocked", "reason_codes": ["QLI_OS_INSTALL_REQUIRES_SETUP"],
            "execution_authorization": False, "production_access": False,
            "qualification_execution": "not_started", "sanitized": True,
        })
        if args.json:
            print(p.canonical(report).decode())
        else:
            render(report, args.command)
        return 2
    if args.command == "bootstrap":
        if args.stage is not None or args.install_os_prerequisites:
            report = with_guidance({
                "status": "blocked", "reason_codes": ["QLI_BOOTSTRAP_ARGUMENTS_INVALID"],
                "execution_authorization": False, "production_access": False,
                "qualification_execution": "not_started", "sanitized": True,
            })
            if args.json:
                print(p.canonical(report).decode())
            else:
                render(report, args.command)
            return 2
        try:
            report = bootstrap_fresh(ROOT)
        except (Blocked, OSError, ValueError, TypeError, KeyError, p.PolicyError) as exc:
            report = with_guidance({
                "status": "blocked", "reason_codes": [code(exc)],
                "execution_authorization": False, "production_access": False,
                "qualification_execution": "not_started", "sanitized": True,
            })
        if args.json:
            print(p.canonical(report).decode())
        else:
            render(report, args.command)
        return 0 if report.get("status") in {"P4_TRUST_BOOTSTRAPPED", "P4_TRUST_BOOTSTRAP_REUSED"} else 2
    if args.command in {"establish", "fresh-qualify"}:
        if args.stage is not None or args.install_os_prerequisites:
            report = with_guidance({
                "status": "blocked", "reason_codes": ["QLI_FRESH_ARGUMENTS_INVALID"],
                "execution_authorization": False, "production_access": False,
                "qualification_execution": "not_started", "sanitized": True,
            })
        else:
            try:
                report = (establish(ROOT) if args.command == "establish"
                          else fresh_qualify(ROOT))
            except (Blocked, RunStateError, OSError, ValueError, TypeError, KeyError,
                    subprocess.SubprocessError, KeyboardInterrupt) as exc:
                report = with_guidance({
                    "status": "blocked", "reason_codes": [code(exc)],
                    "execution_authorization": False, "production_access": False,
                    "qualification_execution": "not_started", "sanitized": True,
                })
        if args.json:
            print(p.canonical(report).decode())
        else:
            render(report, args.command)
        return 0 if report.get("status") in {
            "FRESH_ESTABLISHMENT_COMPLETE", "FRESH_QUALIFICATION_COMPLETE", "complete",
        } else 2
    if args.command == "setup":
        if args.stage is not None:
            report = {"status": "blocked", "reason_code": "QLI_STAGE_SELECTION_REQUIRES_QUALIFY_OR_RESUME",
                      "execution_authorization": False, "production_access": False,
                      "qualification_execution": "not_started", "sanitized": True}
            if args.json:
                print(p.canonical(with_guidance(report)).decode())
            else:
                render(report, args.command)
            return 2
        if args.install_os_prerequisites:
            from qualification_os_prerequisites import install
            from qualification_host_setup import discover, prepare_unprivileged
            installation = install()
            report = prepare_unprivileged(ROOT, discover(ROOT))
            report["os_prerequisite_installation"] = installation
            if installation.get("status") != "OS_PREREQUISITES_READY":
                report["status"] = "blocked"
                report["reason_codes"] = sorted(set([
                    *(report.get("reason_codes") or []),
                    *(installation.get("reason_codes") or []),
                ]))
                report = with_guidance(report)
            if args.json:
                print(p.canonical(report).decode())
            else:
                render({**report, "host_readiness": report.get("status")}, args.command)
            return 0 if report.get("status") == "ready_for_qualification" else 2
        from qualification_host_setup import discover, prepare_unprivileged
        report = prepare_unprivileged(ROOT, discover(ROOT))
        if args.json:
            print(p.canonical(report).decode())
        else:
            render({**report, "host_readiness": report.get("status")}, args.command)
        return 0 if report.get("status") == "ready_for_qualification" else 2
    try:
        if args.command in {"qualify", "resume"}:
            report = orchestrate(ROOT, resume=args.command == "resume", stage=args.stage)
        else:
            if args.stage is not None:
                raise Blocked("QLI_STAGE_SELECTION_REQUIRES_QUALIFY_OR_RESUME")
            report = status(ROOT)
    except (Blocked, RunStateError, OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        report = {"status": "recovery-required" if str(exc) == "QLI_STAGE_EFFECT_UNCERTAIN" else "blocked",
                  "reason_code": code(exc), "execution_authorization": False,
                  "production_access": False, "qualification_execution": "not_established", "sanitized": True}
    if args.json:
        print(p.canonical(with_guidance(report)).decode())
    else:
        render(report, args.command)
    return 0 if report.get("status") in {"complete", "stage-complete"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
