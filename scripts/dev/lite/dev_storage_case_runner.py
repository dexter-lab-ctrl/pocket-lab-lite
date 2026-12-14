#!/usr/bin/env python3
"""Independent P4 case collection and review-controlled signing source.

Only exact source-owned case commands are executed. The canonical catalog
currently has incomplete real-producer scopes; no passing manifest can be
issued for them. Lifecycle collection may run one bounded actual producer
publication in the isolated case checkout, but never provisions production
trust or activates a producer.
"""
from __future__ import annotations

import argparse
from datetime import timedelta
import hashlib
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import sys
import time
import uuid

import dev_storage_assurance as assurance
import dev_storage_case_evidence as cases
import dev_storage_allocation as allocation
import dev_storage_actual_accounting as actual_accounting
import dev_storage_case_resources as resources
import dev_storage_policy as p
from dev_storage_activation import binding_for_workspace
from dev_storage_fs import absolute_dir, read_bounded, relative_dir, require_private
from dev_storage_planning import now_utc
from dev_storage_qualification_preflight import preflight
from dev_storage_receipts import atomic_record, record, reason
from dev_storage_summary_authority import _integration_digest

REVIEW_FIELDS = {"repository", "branch", "source_head", "source_tree", "workspace",
                 "contracts_digest", "qualification_run_id", "executor_id",
                 "producer_id", "artifact_class", "capabilities", "profile_id"}
OPTIONAL_REVIEW_FIELDS = {"allocation", "accounting_authority"}
OPTIONAL_REVIEW_FIELDS |= {"accounting_client_config", "standard_reservation_journal"}
SAFE_ENV = ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WSL_DISTRO_NAME",
            "POCKETLAB_P4_QUALIFICATION_TMPDIR",
            "POCKETLAB_DEV_TMPDIR",
            "POCKETLAB_P4_QUALIFICATION_FAULT",
            "P4_CAPTURE_DIAGNOSTICS")
REASON_CODE_RE = re.compile(r"P4_[A-Z0-9_]{3,160}")
DIAGNOSTIC_RECORD_PREFIXES = (
    "P4_SYNTHETIC_RECEIPT ",
    "P4_TREE_DIAGNOSTIC ",
    "P4_OPEN_MEMBER_DIAGNOSTIC ",
)
# Case receipts include the evidence payload and an independent signature.
# Keep one bounded limit for draft, signed, predecessor and bundle readback
# paths; a 16 KiB draft limit can leave no room for the signed envelope for
# legitimate bounded producer evidence.
CASE_RECEIPT_LIMIT = 64 * 1024


def reviewed(root, review):
    root = Path(root)
    if (not isinstance(review, dict)
            or not set(review).issuperset(REVIEW_FIELDS)
            or not set(review).issubset(REVIEW_FIELDS | OPTIONAL_REVIEW_FIELDS)
            or review["repository"] != "dexter-lab-ctrl/pocket-lab-lite"
            or not re.fullmatch(r"[a-f0-9]{32}", review["qualification_run_id"])
            or not re.fullmatch(r"[a-f0-9]{64}", review["executor_id"])
            or review["capabilities"] not in (["archive", "recover"], ["recover", "restore"], ["quarantine", "recover"], ["recover", "retire"])):
        raise p.PolicyError("P4_CASE_REVIEW_INVALID")
    if "accounting_authority" in review:
        from dev_storage_accounting_authority import validate_trust
        validate_trust(review["accounting_authority"])
    if "accounting_client_config" in review:
        config = Path(review["accounting_client_config"])
        if (not config.is_absolute() or config.is_symlink() or not config.is_file()):
            raise p.PolicyError("P4_ACCOUNTING_CLIENT_CONFIG_INVALID")
    if "standard_reservation_journal" in review:
        journal = Path(review["standard_reservation_journal"])
        if (not journal.is_absolute() or journal.is_relative_to(root)
                or journal.is_symlink() or not journal.parent.is_dir()
                or journal.parent.stat().st_mode & 0o077):
            raise p.PolicyError("P4_STANDARD_RESERVATION_JOURNAL_INVALID")
    if (sys.platform != "linux" or os.environ.get("TERMUX_VERSION")
            or not root.name.startswith("pocketlab-p4-qualification-")
            or root.is_relative_to(Path("/data")) or root.is_relative_to(Path("/mnt"))):
        raise p.PolicyError("P4_CASE_ISOLATED_DEV_PC_REQUIRED")
    with absolute_dir(root) as fd:
        require_private(fd)
    result = preflight(root, review["source_head"], review["branch"],
                       expected_tree=review["source_tree"],
                       expected_workspace=review["workspace"],
                       expected_contracts=review["contracts_digest"])
    binding = binding_for_workspace(review["workspace"], review["producer_id"],
                                    _integration_digest(), review["capabilities"],
                                    artifact_class=review["artifact_class"])
    if binding["profile_id"] != review["profile_id"]:
        raise p.PolicyError("P4_CASE_PROFILE_CHANGED")
    catalog = cases.load_catalog()
    scopes = [scope for scope in catalog["scopes"] if all(
        scope[key] == binding[key] for key in
        ("producer_id", "artifact_class", "capabilities", "profile_id"))]
    if len(scopes) != 1:
        raise p.PolicyError("P4_CASE_SCOPE_UNSUPPORTED")
    return result, binding, catalog, scopes[0]


def accounting_client_for(root, review, budget):
    if budget.get("assurance_profile") == assurance.STANDARD:
        # A Standard operation never turns a locally configured pair into an
        # Enhanced admission.  Enhanced proof is accepted only for a case
        # whose reviewed catalog classification requires it.
        return None
    required = (budget.get("physical_backing_required", False)
                or budget.get("service_attribution_required", False)
                or budget.get("accounting_transaction_required", False))
    config_path = review.get("accounting_client_config")
    if config_path is None:
        from dev_storage_accounting_protocol import require_authorities
        require_authorities(budget, configured=False)
        return None
    config_path = Path(config_path)
    if config_path.is_relative_to(Path(root)):
        raise p.PolicyError("P4_ACCOUNTING_CLIENT_CONFIG_ISOLATION_INVALID")
    from dev_storage_accounting_client import PairedAccountingClient
    client = PairedAccountingClient.from_path(config_path)
    from dev_storage_accounting_protocol import require_authorities
    require_authorities(budget, configured=True)
    if not required:
        # A configured pair is allowed only as an explicit reviewed fixture;
        # it never silently upgrades historical sampled cases.
        return client
    return client


class _ManagedReservation:
    def __init__(self, journal, reservation_id):
        self.journal = journal
        self.reservation_id = reservation_id
        self.row = journal.get(reservation_id)

    def begin(self):
        self.row = self.journal.transition(self.reservation_id, "executing")
        return self.row

    def interrupted(self, reason):
        state = self.row.get("state") if isinstance(self.row, dict) else None
        if state in {"reserved", "executing", "recovering"}:
            self.row = self.journal.transition(self.reservation_id, "interrupted", reason=reason)
        return self.row

    def complete(self, terminal):
        self.row = self.journal.complete(self.reservation_id, terminal)
        return self.row

    def release(self):
        try:
            self.row = self.journal.release(self.reservation_id)
            return self.row
        finally:
            self.journal.close()

    def close(self):
        self.journal.close()


def standard_reservation_for(root, output, archive_root, review, case, budget,
                             binding,
                             *, recovery_case=None, recovery_action=None):
    """Reserve reviewed Standard capacity before producer publication."""
    if not budget.get("managed_reservation_required"):
        return None
    journal_path = review.get("standard_reservation_journal")
    if journal_path is None:
        raise p.PolicyError("P4_STANDARD_RESERVATION_JOURNAL_REQUIRED")
    from dev_storage_accounting_enforcement import native_boundary
    from dev_storage_accounting_journal import ManagedReservationJournal
    if recovery_case is not None:
        if recovery_action not in {"archive", "restore", "quarantine", "retire"}:
            raise p.PolicyError("P4_STANDARD_RECOVERY_ACTION_INVALID")
        recovery_budget = cases.resource_limits(recovery_case, binding=binding)
        recovery_binding = {
            "case_id": recovery_case["case_id"],
            "qualification_run_id": review["qualification_run_id"],
            "executor_id": review["executor_id"],
            "source_head": review["source_head"],
            "source_tree": review["source_tree"],
            "workspace": review["workspace"],
            "producer_id": binding["producer_id"],
            "artifact_class": binding["artifact_class"],
            "producer_profile": review["profile_id"],
            "assurance_profile": recovery_budget["assurance_profile"],
            "assurance_classification": recovery_budget["assurance_classification"],
            "operation": recovery_action,
            "filesystem_identities": [native_boundary(Path(root))["filesystem_identity"]],
        }
        journal = ManagedReservationJournal(journal_path)
        try:
            row = journal.adopt_recovery(recovery_binding)
        except Exception:
            journal.close()
            raise
        return _ManagedReservation(journal, row["reservation_id"])
    paths = [Path(root), Path(output)]
    if archive_root is not None:
        paths.append(Path(archive_root))
    observed = [native_boundary(path) for path in paths]
    grouped = {}
    for row in observed:
        grouped.setdefault(row["filesystem_identity"], []).append(row)
    boundaries = []
    for filesystem_identity, rows in sorted(grouped.items()):
        sample = rows[0]
        boundaries.append({
            "filesystem_identity": filesystem_identity,
            "free_bytes": min(row["free_bytes"] for row in rows),
            "free_inodes": min(row["free_inodes"] for row in rows),
            "protected_free_bytes": budget["free_bytes_reserve"],
            "protected_free_inodes": budget["free_inode_reserve"],
            "required_bytes": budget["managed_peak_bytes"],
            "required_inodes": budget["managed_inode_budget"],
        })
    reservation_id = uuid.uuid4().hex
    binding = {
        "case_id": case["case_id"],
        "qualification_run_id": review["qualification_run_id"],
        "executor_id": review["executor_id"],
        "source_head": review["source_head"],
        "source_tree": review["source_tree"],
        "workspace": review["workspace"],
        "producer_id": review["producer_id"],
        "artifact_class": review["artifact_class"],
        "producer_profile": review["profile_id"],
        "assurance_profile": budget["assurance_profile"],
        "assurance_classification": budget["assurance_classification"],
        "operation": (case.get("lifecycle") or {}).get("operation", "publish"),
        "boundary_digests": sorted(p.digest(row) for row in observed),
        "filesystem_identities": sorted(grouped),
    }
    from datetime import datetime, timezone
    expires = p.utc((datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat())
    journal = ManagedReservationJournal(journal_path)
    try:
        journal.reserve(reservation_id=reservation_id, binding=binding,
                        boundaries=boundaries, expires_at=expires)
    except Exception:
        journal.close()
        raise
    return _ManagedReservation(journal, reservation_id)


def capture(argv, *, cwd, env, seconds, output_limit, resource_scope=None,
            combined_digest=None, structured=None, deadline=None):
    """Bounded subprocess observation; do not retain arbitrary subprocess output."""
    started = time.monotonic()
    digest = hashlib.sha256()
    count = 0
    complete = True
    code = None
    disposition = "incomplete"
    reason_codes = set()
    diagnostic_records = []
    process = None
    try:
        if resource_scope is None:
            process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       start_new_session=True)
        else:
            gate_read, gate_write = os.pipe()
            try:
                process = subprocess.Popen([sys.executable, str(Path(resources.__file__).resolve()),
                                            "--gated", str(gate_read), *argv],
                                           cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                           start_new_session=True, pass_fds=(gate_read,))
                resource_scope.attach(process.pid)
                if os.write(gate_write, b"S") != 1:
                    raise p.PolicyError("P4_CASE_RESOURCE_GATE_FAILED")
            finally:
                os.close(gate_read)
                os.close(gate_write)
        with selectors.DefaultSelector() as ready:
            ready.register(process.stdout, selectors.EVENT_READ)
            while True:
                remaining = seconds - (time.monotonic() - started)
                if deadline is not None:
                    remaining = min(remaining, deadline - time.monotonic())
                if remaining <= 0:
                    disposition, complete = "interrupted", False
                    break
                if resource_scope is not None:
                    resource_scope.sample()
                if not ready.select(min(remaining, 0.25)):
                    continue
                chunk = os.read(process.stdout.fileno(), min(65536, output_limit - count + 1))
                if not chunk:
                    code = process.wait(timeout=max(0.01, remaining))
                    if resource_scope is not None:
                        while resource_scope.child_populated():
                            if (time.monotonic() - started >= seconds
                                    or (deadline is not None and time.monotonic() >= deadline)):
                                raise subprocess.TimeoutExpired(argv, seconds)
                            resource_scope.sample()
                            time.sleep(0.05)
                    disposition = "passed" if code == 0 else "failed"
                    break
                allowed = min(len(chunk), output_limit - count)
                text = chunk[:allowed].decode("utf-8", errors="replace")
                reason_codes.update(REASON_CODE_RE.findall(text))
                for line in text.splitlines():
                    prefix = next((value for value in DIAGNOSTIC_RECORD_PREFIXES
                                   if line.startswith(value)), None)
                    if prefix is not None:
                        try:
                            value = p.decode(line[len(prefix):].encode())
                        except (ValueError, TypeError):
                            continue
                        if isinstance(value, dict):
                            diagnostic_records.append(value)
                digest.update(chunk[:allowed])
                if combined_digest is not None:
                    combined_digest.update(chunk[:allowed])
                if structured is not None:
                    if len(structured) + allowed > 64 * 1024:
                        disposition, complete = "blocked", False
                        break
                    structured.extend(chunk[:allowed])
                count += allowed
                if allowed != len(chunk):
                    disposition, complete = "blocked", False
                    break
    except KeyboardInterrupt:
        disposition, complete = "interrupted", False
    except subprocess.TimeoutExpired:
        disposition, complete = "interrupted", False
    except (OSError, ValueError):
        disposition, complete = "blocked", False
    finally:
        if process is not None:
            # Signal only the group of a still-live child that this collector
            # created. Never signal an unknown group after parent exit.
            if resource_scope is not None and not getattr(resource_scope, "whole_case", False):
                try:
                    resource_scope.stop()
                except (OSError, ValueError, KeyError):
                    disposition, complete = "incomplete", False
            if process.poll() is None:
                try:
                    # When attachment failed, the gated child cannot have
                    # executed the producer command.
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired):
                    disposition, complete = "incomplete", False
            code = process.poll()
            if process.stdout is not None:
                process.stdout.close()
    elapsed = max(0, int((time.monotonic() - started) * 1000))
    if elapsed > seconds * 1000 and disposition == "passed":
        disposition = "incomplete"
    payload = {"exit_code": code if code is not None and -255 <= code <= 255 else None,
               "elapsed_ms": min(elapsed, 3600000), "output_bytes": count,
               "output_digest": digest.hexdigest(), "output_complete": complete}
    payload["reason_codes"] = sorted(reason_codes)
    payload["diagnostic_records"] = diagnostic_records[:8]
    if resource_scope is not None:
        try:
            payload["resources"] = resource_scope.observation()
            accounting = getattr(resource_scope, "accounting", None)
            # Exact allocation evidence is attached only after the operation
            # and terminal proof are complete below.  The initial Standard
            # scope observation is intentionally v1-shaped, so validating it
            # against the exact v2 contract here would mark a valid Q8-003
            # execution incomplete before the signed proof is bound.
            exact_pending = getattr(resource_scope, "budget", {}).get(
                "exact_storage_required", False)
            if (accounting is None or getattr(accounting, "finalized", False)) and not exact_pending:
                cases.verify_resources(payload["resources"], resource_scope.budget)
        except (OSError, ValueError, KeyError, TypeError):
            disposition = "incomplete"
    return disposition, payload


def capture_observed_case(argv, *, cwd, env, seconds, output_limit, resource_scope,
                          before, after, combined_digest=None, deadline=None,
                          operation_filesystem_sampling=True):
    """Three source-owned phases under one cgroup and one cumulative budget."""
    started = time.monotonic()
    digest = hashlib.sha256()
    total = 0
    complete = True
    result = "incomplete"
    baseline = observation = None
    diagnostic_reason_codes = set()
    diagnostic_records = []
    payload = {"exit_code": None, "output_bytes": 0, "output_complete": False}
    phase_env = dict(env)
    for phase, command in (("before", before), ("operation", argv), ("after", after)):
        remaining = seconds - (time.monotonic() - started)
        if deadline is not None:
            remaining = min(remaining, deadline - time.monotonic())
        if remaining <= 0 or total >= output_limit:
            result, complete = "interrupted", False
            break
        data = bytearray() if phase != "operation" else None
        kwargs = {"cwd": cwd, "env": phase_env, "seconds": remaining,
                  "output_limit": output_limit - total,
                  "resource_scope": resource_scope,
                  "combined_digest": combined_digest or digest, "structured": data}
        if deadline is not None:
            kwargs["deadline"] = deadline
        scoped_sampling = (resource_scope is not None
                           and getattr(resource_scope, "accounting", None) is not None)
        previous_sampling = (getattr(resource_scope, "filesystem_sampling", True)
                             if scoped_sampling else None)
        if scoped_sampling:
            # The before/after commands are independent read-only observers.
            # Avoid enumerating the same mutable producer root concurrently
            # with them; capture() performs a terminal accounting sample after
            # the observer exits.  The producer operation keeps transition
            # sampling enabled for temporary/staging peak attribution.
            resource_scope.filesystem_sampling = (
                phase == "operation" and operation_filesystem_sampling)
        try:
            result, payload = capture(command, **kwargs)
        finally:
            if scoped_sampling:
                resource_scope.filesystem_sampling = previous_sampling
        total += payload["output_bytes"]
        diagnostic_reason_codes.update(payload.get("reason_codes", []))
        diagnostic_records.extend(payload.get("diagnostic_records", []))
        complete = complete and payload["output_complete"]
        if result != "passed":
            break
        if data is not None:
            try:
                value = p.decode(bytes(data))
                if not isinstance(value, dict):
                    raise p.PolicyError("P4_CASE_OBSERVER_OUTPUT_INVALID")
                if phase == "before":
                    baseline = value
                    phase_env["POCKETLAB_P4_OBSERVER_BASELINE"] = p.canonical(value).decode()
                else:
                    observation = value
            except (ValueError, TypeError, KeyError):
                result, complete = "incomplete", False
                break
    elapsed = max(0, int((time.monotonic() - started) * 1000))
    if result == "passed" and (baseline is None or observation is None or elapsed > seconds * 1000):
        result, complete = "incomplete", False
    output = {"exit_code": payload["exit_code"], "elapsed_ms": min(elapsed, 3600000),
              "output_bytes": total, "output_digest": digest.hexdigest(),
              "output_complete": complete}
    if os.environ.get("P4_CAPTURE_DIAGNOSTICS") == "1" and diagnostic_reason_codes:
        print("P4_CAPTURE_DIAGNOSTIC " + p.canonical({
            "reason_codes": sorted(diagnostic_reason_codes),
            "records": diagnostic_records[:8]}).decode(), file=sys.stderr)
    if "resources" in payload:
        output["resources"] = payload["resources"]
    return result, output, baseline, observation


def _case(catalog, scope, case_id):
    matching = [row for row in catalog["cases"] if row["case_id"] == case_id]
    if len(matching) != 1 or case_id not in scope["case_ids"]:
        raise p.PolicyError("P4_CASE_SELECTOR_UNSUPPORTED")
    return matching[0]


def collect(root, review, case_id, output, *, intent, previous=None, real_producer=False):
    if intent != "collect-case:" + review["qualification_run_id"] + ":" + case_id:
        raise p.PolicyError("P4_CASE_EXPLICIT_COLLECTION_REQUIRED")
    _, binding, catalog, scope = reviewed(root, review)
    case = _case(catalog, scope, case_id)
    budget = cases.resource_limits(case, binding=binding)
    accounting_client = accounting_client_for(root, review, budget)
    argv = case["command"]
    lane = None
    lifecycle_action = None
    context_path = None
    archive_root = None
    prepared_reference = None
    prepared_reference_run = None
    prepared_reference_record = None
    recovery_case = None
    recovery_action = None
    managed_reservation = None
    synthetic = cases.synthetic_lane(case)
    if synthetic:
        argv = [sys.executable, *argv[1:]]
    elif argv[0] == "python" and argv[1:4] == ["-m", "pytest", "-q"]:
        argv = [sys.executable, *argv[1:]]
    elif len(argv) == 3 and argv[:2] == ["python", "scripts/dev/lite/dev_storage_real_case.py"]:
        from dev_storage_real_case import LANES
        lane = argv[2]
        if not real_producer or LANES.get(lane) != binding["producer_id"]:
            raise p.PolicyError("P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED")
        argv = [sys.executable, *argv[1:]]
    elif cases.lifecycle_lane(case) is not None:
        from dev_storage_real_case import LANES
        lane, lifecycle_action = cases.lifecycle_lane(case)
        if not real_producer or LANES.get(lane) != binding["producer_id"]:
            raise p.PolicyError("P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED")
        context_path = os.environ.get("POCKETLAB_P4_QUALIFICATION_CONTEXT")
        archive_root = os.environ.get("POCKETLAB_P4_QUALIFICATION_ARCHIVE_ROOT")
        if not context_path or not archive_root:
            raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REQUIRED")
        context_path, archive_root = Path(context_path), Path(archive_root)
        if (not context_path.is_absolute() or not archive_root.is_absolute()
                or context_path.is_relative_to(root) or archive_root.is_relative_to(root)):
            raise p.PolicyError("P4_QUALIFICATION_CONTEXT_ISOLATION_INVALID")
        prepared_reference = os.environ.get("POCKETLAB_P4_LIFECYCLE_REFERENCE")
        if prepared_reference is not None:
            if (lifecycle_action not in {"restore", "recover"}
                    or not re.fullmatch(r"[a-f0-9]{64}", prepared_reference)):
                raise p.PolicyError("P4_REAL_LIFECYCLE_REFERENCE_INVALID")
            from dev_storage_real_lifecycle_case import verify_prepared_reference
            prepared_reference_record = verify_prepared_reference(
                root, prepared_reference, producer=binding["producer_id"],
                action=lifecycle_action)
            prepared_reference_run = prepared_reference_record["plan"]["producer_run_id"]
            if lifecycle_action == "recover":
                recovery_action = prepared_reference_record["plan"]["action"]
                candidates = [row for row in catalog["cases"]
                              if row.get("lifecycle", {}).get("recovery") == case_id
                              and row.get("lifecycle", {}).get("lane") == lane
                              and row.get("lifecycle", {}).get("operation") == recovery_action
                              and row.get("artifact_class") == binding["artifact_class"]
                              and row.get("profile") == binding["profile_id"]]
                if len(candidates) != 1:
                    raise p.PolicyError("P4_STANDARD_RECOVERY_CASE_NOT_UNIQUE")
                recovery_case = candidates[0]
        argv = [sys.executable, *argv[1:], "--context", str(context_path),
                "--archive-root", str(archive_root),
                "--artifact-class", binding["artifact_class"],
                "--profile", binding["profile_id"], "--case-id", case_id]
    elif argv[0] != "task" or len(argv) != 2 or argv[1] not in {
            "lite:dev:storage:p4:qualification:preflight",
            "lite:dev:storage:p4:qualification:static",
            "lite:dev:storage:policy:regression"}:
        raise p.PolicyError("P4_CASE_COMMAND_UNSUPPORTED")
    if real_producer and lane is None:
        raise p.PolicyError("P4_REAL_CASE_SELECTOR_REQUIRED")
    if previous is not None:
        p.validate_schema("p4-qualification-case-receipt", previous)
        old = previous["body"]
        if (old["qualification_run_id"] != review["qualification_run_id"] or old["binding"] != binding
                or old["source_head"] != review["source_head"] or old["source_tree"] != review["source_tree"]
                or old["executor_id"] != review["executor_id"] or old["case_id"] == case_id):
            raise p.PolicyError("P4_CASE_PREDECESSOR_CHANGED")
    # A separate private evidence directory is required. No raw output or
    # environment values are stored; the observed output digest is attested.
    output = Path(output)
    if not output.is_absolute() or output.is_relative_to(root):
        raise p.PolicyError("P4_CASE_EVIDENCE_DIRECTORY_REQUIRED")
    case_started_monotonic = time.monotonic()
    with absolute_dir(output) as fd:
        require_private(fd)
        with relative_dir(fd, actual_accounting.OBSERVATION_DIRECTORY,
                          create=True, private=True):
            pass
        observation_output = actual_accounting.observation_root(output)
        env = {name: os.environ[name] for name in SAFE_ENV if name in os.environ}
        env.update(HOME=str(output), TMPDIR=str(output), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
                   GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
                   POCKETLAB_P4_EXPECTED_HEAD=review["source_head"],
                   POCKETLAB_P4_EXPECTED_BRANCH=review["branch"],
                   POCKETLAB_P4_EXPECTED_TREE=review["source_tree"],
                   POCKETLAB_P4_EXPECTED_WORKSPACE=review["workspace"],
                   POCKETLAB_P4_EXPECTED_CONTRACTS=review["contracts_digest"])
        if lane is not None:
            env["POCKETLAB_P4_REAL_CASE"] = lane
            env["POCKETLAB_P4_CASE_ID"] = case_id
        if prepared_reference_run is not None:
            env["POCKETLAB_P4_REAL_CASE_REFERENCE_RUN"] = prepared_reference_run
        fixture = None
        synthetic_observation = None
        lifecycle_observation = None
        began = now_utc()
        case_deadline = case_started_monotonic + case["resource_budget"]["seconds"]
        case_review = {**review, "case_id": case_id}
        fixture_output = output
        initial = None
        cfg = None
        initial_resource_state = None
        from dev_storage_archive import assert_disjoint_local
        with absolute_dir(root) as repo_fd:
            assert_disjoint_local(fd, output, repo_fd, root)
        exact = budget.get("exact_storage_required", False)
        if exact:
            if not synthetic or case_id != allocation.CASE:
                raise p.PolicyError("P4_CASE_EXACT_STORAGE_ACCOUNTING_UNSUPPORTED")
            cfg = allocation.config(review)
            mount = Path(cfg["mount"])
            with absolute_dir(mount) as mounted:
                assert_disjoint_local(mounted, mount, fd, output)
            fixture_output = mount / "output"
        parent = os.environ.get("POCKETLAB_P4_CGROUP_PARENT")
        expected_parent = os.environ.get("POCKETLAB_P4_CGROUP_IDENTITY")
        if budget.get("assurance_profile") == assurance.ENHANCED and (
                not parent or not expected_parent or not re.fullmatch(r"[a-f0-9]{64}", expected_parent)):
            raise p.PolicyError("P4_CASE_RESOURCE_DELEGATION_REQUIRED")
        if budget.get("whole_case_resource_required", False):
            initial_resource_state = resources.prepare_whole_case(
                parent, expected_parent, budget, root, fixture_output)
        if exact:
            initial = allocation.begin(root, review)
            env.update(HOME=str(mount / "temporary"), TMPDIR=str(mount / "temporary"),
                       PYTHONDONTWRITEBYTECODE="1",
                       POCKETLAB_P4_ALLOCATION_BINDING=p.canonical([cfg, allocation.scope(review), initial]).decode())
        if synthetic:
            from dev_storage_synthetic_case import name
            env["POCKETLAB_P4_SYNTHETIC_SCOPE"] = str(fixture_output / name(review["qualification_run_id"]))
            env["POCKETLAB_P4_SYNTHETIC_REVIEW"] = p.canonical(case_review).decode()
        accounting_scope = None
        accounting_pair = None
        if lifecycle_action is not None or lane is not None:
            managed_reservation = standard_reservation_for(
                root, fixture_output, archive_root, review, case, budget, binding,
                recovery_case=recovery_case, recovery_action=recovery_action)
            if managed_reservation is not None:
                if managed_reservation.row.get("state") == "reserved":
                    managed_reservation.begin()
                elif managed_reservation.row.get("state") != "recovering":
                    raise p.PolicyError("P4_STANDARD_RESERVATION_STATE_INVALID")
                if lane is not None and managed_reservation.row.get("state") == "executing":
                    env["POCKETLAB_P4_STANDARD_RESERVATION"] = p.canonical({
                        "journal": str(managed_reservation.journal.path),
                        "reservation_id": managed_reservation.reservation_id}).decode("ascii")
        resource_context = (
            resources.scope(parent, expected_parent,
                            {**budget, "exact_storage_required": False}, root,
                            fixture_output, accounting_scope=None,
                            deadline=case_deadline,
                            whole_case=budget.get("whole_case_resource_required", False),
                            initial_state=initial_resource_state)
            if budget.get("assurance_profile") == assurance.ENHANCED else
            resources.standard_scope(root, fixture_output, budget,
                                    accounting_scope=None, deadline=case_deadline))
        with resource_context as resource_scope:
            if lifecycle_action is not None:
                accounting_scope = actual_accounting.begin(
                    root=root, case_id=case_id,
                    qualification_run_id=review["qualification_run_id"],
                    source_head=review["source_head"], source_tree=review["source_tree"],
                    binding=binding, operation=lifecycle_action,
                    output=observation_output,
                    archive_root=archive_root, context_parent=context_path.parent,
                    budget=budget, deadline=case_deadline)
                resource_scope.accounting = accounting_scope
            if accounting_client is not None:
                if lifecycle_action is None:
                    raise p.PolicyError("P4_ACCOUNTING_LIFECYCLE_CASE_REQUIRED")
                from dev_storage_accounting_protocol import LIMITS, TYPES
                capabilities = accounting_client.capabilities()
                if (set(capabilities) != set(TYPES)
                        or any(capabilities[kind].get("development_only") is not True
                               or capabilities[kind].get("adapter", {}).get("supported") is not True
                               for kind in TYPES)):
                    raise p.PolicyError("P4_ACCOUNTING_ENFORCEMENT_UNAVAILABLE")
                resource_scope_identity = p.digest(resource_scope.group)
                accounting_expected = {
                    "case_id": case_id,
                    "qualification_run_id": review["qualification_run_id"],
                    "executor_id": review["executor_id"],
                    "source_head": review["source_head"],
                    "source_tree": review["source_tree"],
                    "producer_id": binding["producer_id"],
                    "artifact_class": binding["artifact_class"],
                    "profile_id": binding["profile_id"],
                    "operation": lifecycle_action,
                    "workspace": binding["workspace"],
                    "contract_digest": binding["contract_digest"],
                    "resource_scope_identity": resource_scope_identity,
                    "producer_run_id": "0" * 32,
                    "artifact_generation": "0" * 32,
                }
                pair_budgets = {kind: {key: budget[key] for key in LIMITS}
                                for kind in TYPES}
                accounting_pair = accounting_client.reserve_and_begin(
                    expected=accounting_expected, budgets=pair_budgets,
                    expires_at=p.utc((p.instant(now_utc()) + timedelta(minutes=30)).isoformat()))
            if lifecycle_action is not None:
                # Publication is an actual producer phase. Only after its
                # descriptor-bound readback is complete is the disposable
                # qualification context issued for the exact generation.
                from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
                import dev_storage_qualification_authority as qualification
                publication_digest = hashlib.sha256()
                publication_before = [sys.executable,
                                      "scripts/dev/lite/dev_storage_real_case.py",
                                      "--observe-before", lane]
                publication_after = [sys.executable,
                                     "scripts/dev/lite/dev_storage_real_case.py",
                                     ("--observe-reference" if prepared_reference
                                      else "--observe-after"), lane]
                # A restore/recovery case may consume a prior exact P3
                # reference prepared by a separate actual-producer archive
                # case.  In that mode the current case performs independent
                # readback only; it must not publish a second generation or
                # silently create a second lifecycle domain.
                publication_script = (publication_after if prepared_reference
                                       else [sys.executable,
                                             "scripts/dev/lite/dev_storage_real_case.py", lane])
                publication_result, publication_observed, publication_baseline, publication_terminal = capture_observed_case(
                    publication_script, cwd=root, env=env,
                    seconds=case["resource_budget"]["seconds"],
                    output_limit=case["resource_budget"]["output_bytes"],
                    resource_scope=resource_scope, before=publication_before,
                    after=publication_after, combined_digest=publication_digest,
                    deadline=case_deadline,
                    # Publication initializes and updates the same private P3
                    # journal that is included in the descriptor-bound
                    # producer-state root.  A concurrent filesystem walk
                    # would therefore turn an expected journal transition
                    # into P3_SOURCE_CHANGED and kill an otherwise bounded
                    # producer.  Keep process/capacity monitoring active and
                    # require the descriptor-bound accounting sample after
                    # publication has drained, just as for the lifecycle
                    # operation below.
                    operation_filesystem_sampling=False)
                result, observed = publication_result, publication_observed
                if result == "passed":
                    preservation = publication_terminal.get("preservation", {})
                    if (preservation.get("before") != publication_baseline.get("preserved")
                            or preservation.get("after_digest") != p.digest(publication_baseline.get("preserved"))):
                        result = "incomplete"
                if result == "passed":
                    target = [row for row in publication_terminal.get("artifacts", [])
                              if row["artifact_class"] == binding["artifact_class"]
                              and row["profile_id"] == binding["profile_id"]]
                    if prepared_reference:
                        from dev_storage_real_lifecycle_case import verify_prepared_reference
                        try:
                            verify_prepared_reference(
                                root, prepared_reference,
                                producer=binding["producer_id"],
                                run=target[0]["run_id"] if len(target) == 1 else None,
                                action=lifecycle_action)
                        except (OSError, ValueError, KeyError, TypeError, p.PolicyError):
                            target = []
                    if len(target) != 1 or context_path.exists():
                        result = "incomplete"
                    else:
                        accounting_scope.bind_artifact(target[0]["run_id"], target[0]["run_id"])
                        key = Ed25519PrivateKey.generate()
                        context = qualification.issue(
                            key, root=root,
                            qualification_run_id=review["qualification_run_id"],
                            case_id=case_id, source_head=review["source_head"],
                            source_tree=review["source_tree"], branch=review["branch"],
                            contracts_digest=review["contracts_digest"],
                            producer_id=binding["producer_id"],
                            artifact_class=binding["artifact_class"],
                            profile_id=binding["profile_id"], action=lifecycle_action,
                            producer_run_id=target[0]["run_id"],
                            artifact_generation=target[0]["run_id"],
                            assurance_profile=budget["assurance_profile"],
                            assurance_classification=budget["assurance_classification"],
                            accounting_authority=review.get("accounting_authority"))
                        with absolute_dir(context_path.parent) as context_parent:
                            require_private(context_parent)
                            atomic_record(context_parent, context_path.name, context,
                                          schema="p4-qualification-execution", limit=32 * 1024)
                        if (binding["producer_id"] == "source-packaging"
                                and budget["assurance_profile"] == assurance.STANDARD
                                and prepared_reference is None):
                            from dev_storage_package_authority import publish_standard_classification
                            with qualification.scope(context, root):
                                publish_standard_classification(root, target[0]["run_id"], key)
                        accounting_scope.bind_context(context)
                        if accounting_pair is not None:
                            generation_binding = {
                                **accounting_pair.expected,
                                "qualification_context_digest": p.digest(context),
                                "producer_run_id": target[0]["run_id"],
                                "artifact_generation": target[0]["run_id"],
                            }
                            accounting_pair.finalize_generation(generation_binding)
                            accounting_expected = generation_binding
                        observation_path = observation_output / "lifecycle-observation.json"
                        publication_observation_path = observation_output / "publication-observation.json"
                        with absolute_dir(observation_output) as observation_fd:
                            atomic_record(observation_fd, publication_observation_path.name,
                                          publication_terminal, limit=64 * 1024)
                        operation_argv = [*argv, "--observation-output", str(observation_path),
                                          "--publication-digest", p.digest(publication_terminal),
                                          "--publication-observation",
                                          str(publication_observation_path),
                                          "--contract-digest", binding["contract_digest"]]
                        if prepared_reference:
                            operation_argv.extend(["--reference", prepared_reference])
                        remaining_seconds = case["resource_budget"]["seconds"] - publication_observed["elapsed_ms"] / 1000
                        remaining_output = case["resource_budget"]["output_bytes"] - publication_observed["output_bytes"]
                        if remaining_seconds <= 0 or remaining_output <= 0:
                            result = "interrupted"
                        else:
                            operation_deadline = case_deadline
                            # P3 mutates its private journal with atomic
                            # checkpoints while this child is running.  A
                            # concurrent descriptor-bound filesystem walk can
                            # legitimately observe a changing journal entry
                            # and must not turn that protective signal into a
                            # false operation failure.  Keep cgroup sampling
                            # and the monotonic deadline active, then require
                            # the terminal filesystem sample after the child
                            # has drained.
                            previous_sampling = resource_scope.filesystem_sampling
                            resource_scope.filesystem_sampling = False
                            try:
                                op_result, op_observed = capture(
                                    operation_argv, cwd=root, env=env,
                                    seconds=min(remaining_seconds,
                                                max(0, operation_deadline - time.monotonic())),
                                    output_limit=remaining_output,
                                    resource_scope=resource_scope,
                                    combined_digest=publication_digest,
                                    deadline=operation_deadline)
                            finally:
                                resource_scope.filesystem_sampling = previous_sampling
                            result, observed = op_result, op_observed
                            observed["output_bytes"] += publication_observed["output_bytes"]
                            observed["elapsed_ms"] = min(
                                3600000, observed["elapsed_ms"] + publication_observed["elapsed_ms"])
                            observed["output_complete"] = (
                                publication_observed["output_complete"]
                                and observed["output_complete"])
                            observed["output_digest"] = publication_digest.hexdigest()
                            if result == "passed":
                                try:
                                    lifecycle_observation = p.load_json(observation_path, limit=64 * 1024)
                                except (OSError, ValueError, KeyError, TypeError):
                                    result = "incomplete"
            elif synthetic or lane is not None:
                script = argv[1]
                before = [sys.executable, script, "--observe-before"] + ([] if synthetic else [lane])
                after = [sys.executable, script, "--observe-after"] + ([] if synthetic else [lane])
                result, observed, baseline, observation = capture_observed_case(
                    argv, cwd=root, env=env, seconds=case["resource_budget"]["seconds"],
                    output_limit=case["resource_budget"]["output_bytes"],
                    resource_scope=resource_scope, before=before, after=after,
                    deadline=case_deadline)
                if result == "passed":
                    if synthetic:
                        if observation.get("input_digest") != p.digest(baseline):
                            result = "incomplete"
                        else:
                            synthetic_observation = observation
                    else:
                        preservation = observation.get("preservation", {})
                        if (preservation.get("before") != baseline.get("preserved")
                                or preservation.get("after_digest") != p.digest(baseline.get("preserved"))):
                            result = "incomplete"
                        else:
                            fixture = observation
            else:
                result, observed = capture(argv, cwd=root, env=env,
                                           seconds=case["resource_budget"]["seconds"],
                                           output_limit=case["resource_budget"]["output_bytes"],
                                           resource_scope=resource_scope,
                                           deadline=case_deadline)
            if lifecycle_action is not None and accounting_scope is not None:
                if result == "passed" and lifecycle_observation is not None:
                    resource_value = observed.get("resources")
                    if not isinstance(resource_value, dict):
                        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_RESOURCE_OBSERVATION_REQUIRED")
                    final_accounting = accounting_scope.finish(
                        resource_scope_identity=resource_value["scope_identity"],
                        lifecycle_observation=lifecycle_observation)
                    # Keep finalization and the terminal cgroup observation
                    # inside the scope context.  The scope owns descriptor
                    # leases that are closed when the context exits; observing
                    # it afterward would turn a valid case into EBADF.
                    if resource_scope.whole_case:
                        resource_value = resource_scope.observation()
                    else:
                        resource_value.update({
                            "schema_version": "pocketlab-lite.p4-case-resources/v3",
                            "temporary_peak_bytes": final_accounting["peaks"]["temporary_bytes"],
                            "staging_peak_bytes": final_accounting["peaks"]["staging_bytes"],
                            "archive_restore_peak_bytes": final_accounting["peaks"]["archive_restore_bytes"],
                            "aggregate_peak_bytes": final_accounting["peaks"]["aggregate_incremental_bytes"],
                            "filesystem_peak_status": "bounded_local_filesystem_blocks_sampled",
                            "accounting": final_accounting,
                        })
                    if accounting_pair is not None:
                        from dev_storage_accounting_client import measurements_from_case
                        accounting_pair.finish(
                            measurements=measurements_from_case(
                                final_accounting, resource_value, lifecycle_observation,
                                accounting_pair.reservations),
                            terminal_bindings={kind: __import__(
                                "dev_storage_accounting_client", fromlist=["terminal_binding"]
                            ).terminal_binding(lifecycle_observation)
                                             for kind in ("physical_backing", "service_resource")},
                            now=lifecycle_observation["observed_at"])
                        resource_value["independent_accounting_transactions"] = accounting_pair.evidence()
                    observed["resources"] = resource_value
                    lifecycle_observation["resource_observation_identity"] = p.digest(resource_value)
                    lifecycle_observation["observation_digest"] = p.digest({
                        key: value for key, value in lifecycle_observation.items()
                        if key != "observation_digest"})
                    accounting_expected = cases._actual_accounting_expected(
                        {"case_id": case_id,
                         "qualification_run_id": review["qualification_run_id"],
                         "executor_id": review["executor_id"],
                         "source_head": review["source_head"],
                         "source_tree": review["source_tree"],
                         "lifecycle_observation": lifecycle_observation},
                        case, binding, resource_value)
                    cases.verify_resources(
                        resource_value, budget,
                        accounting_context=accounting_expected,
                        lifecycle_observation=lifecycle_observation,
                        accounting_authority=review.get("accounting_authority"),
                        accounting_client=accounting_client)
                elif isinstance(observed.get("resources"), dict):
                    # An open actual-accounting snapshot is never emitted as a
                    # successful or signable lifecycle resource receipt.
                    # Keep only the historical v1 fields.  A v3 snapshot has
                    # additional accounting fields that are intentionally not
                    # valid in an incomplete receipt; mutating its version
                    # alone would make the failure draft schema-invalid.
                    value = observed["resources"]
                    fields = (
                        "scope_identity", "cpu_usec", "peak_memory_bytes",
                        "peak_processes", "oom_kills", "process_limit_events",
                        "population_drained", "capacity_samples", "capacity_before",
                        "capacity_minimum_sampled", "memory_limit_bytes", "process_limit")
                    if all(field in value for field in fields):
                        observed["resources"] = {
                            "schema_version": resources.VERSION,
                            **{field: value[field] for field in fields},
                            "temporary_peak_bytes": None,
                            "archive_restore_peak_bytes": None,
                            "filesystem_peak_status": "unavailable_shared_filesystem",
                        }
                    else:
                        observed.pop("resources", None)
            if (accounting_pair is not None and not accounting_pair.committed
                    and (result != "passed" or lifecycle_observation is None)):
                accounting_pair.abort("case-" + str(result))
            if managed_reservation is not None and result != "passed":
                managed_reservation.interrupted("case-" + str(result))
                managed_reservation.close()
        if exact:
            proof = allocation.finish(root, review, initial)
            peaks = allocation.verify_proof(proof, allocation.scope(review), cfg["public_key"])
            if "resources" in observed:
                observed["resources"] = exact_resource_payload(
                    observed["resources"], proof, peaks)
                cases.verify_resources(observed["resources"], budget,
                                       context=allocation.scope(review), allocation_key=cfg["public_key"])
            else:
                result = "incomplete"
        if time.monotonic() >= case_deadline:
            raise p.PolicyError("P4_CASE_DEADLINE_EXCEEDED")
        observed["case_elapsed_ms"] = min(
            3600000, max(0, int((time.monotonic() - case_started_monotonic) * 1000)))
        if observed["case_elapsed_ms"] > case["resource_budget"]["seconds"] * 1000:
            raise p.PolicyError("P4_CASE_DEADLINE_EXCEEDED")
        try:
            reviewed(root, review)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError):
            result = "incomplete"
        ended = now_utc()
        if p.instant(ended) < p.instant(began):
            raise p.PolicyError("P4_CASE_CLOCK_REGRESSED")
        if fixture is not None and "resources" not in observed:
            fixture = None
            result = "incomplete"
        if lifecycle_action is not None and (lifecycle_observation is None
                                             or "resources" not in observed):
            lifecycle_observation = None
            result = "incomplete"
        if synthetic_observation is not None and "resources" not in observed:
            synthetic_observation = None
            result = "incomplete"
        receipt_observed = receipt_evidence_payload(observed)
        body = {"schema_version": cases.CASE_V6 if lifecycle_observation is not None else cases.CASE_V4 if synthetic_observation is not None else cases.CASE_V5 if fixture is not None else cases.CASE_V1,
                "binding": binding, "source_head": review["source_head"],
                "source_tree": review["source_tree"], "qualification_run_id": review["qualification_run_id"],
                "scenario_id": case["scenario_id"], "case_id": case_id,
                "definition_digest": p.digest(case), "fixture_digest": p.digest(lifecycle_observation if lifecycle_observation is not None else synthetic_observation if synthetic_observation is not None else fixture if fixture is not None else case["fixture"]),
                "executor_id": review["executor_id"], "started_at": began, "completed_at": ended,
                "result": result, "expected_outcome": case["expected_outcome"],
                "evidence_payload": receipt_observed, "evidence_payload_digest": p.digest(receipt_observed),
                "previous_receipt": p.digest(previous) if previous is not None else None}
        assurance_value = assurance.for_case(case, catalog)
        body["assurance_profile"] = assurance_value["profile"]
        body["assurance_classification"] = assurance_value["classification"]
        if synthetic_observation is not None:
            body["synthetic_observation"] = synthetic_observation
            cases.verify_fixture(body, case, binding)
        if fixture is not None:
            body["fixture_observation"] = fixture
            cases.verify_fixture(body, case, binding,
                                 accounting_client=accounting_client)
        if lifecycle_observation is not None:
            body["lifecycle_observation"] = lifecycle_observation
            cases.verify_fixture(body, case, binding,
                                 accounting_client=accounting_client)
        if managed_reservation is not None and result == "passed":
            terminal = {
                "case_id": case_id,
                "evidence_payload_digest": p.digest(observed),
                "lifecycle_observation_digest": p.digest(lifecycle_observation)
                if lifecycle_observation is not None else None,
            }
            completed = managed_reservation.complete(terminal)
            body["managed_reservation"] = {
                "reservation_id": managed_reservation.reservation_id,
                "terminal_digest": p.digest(completed["terminal"]),
                "journal_version": "pocketlab-lite.p4-standard-reservation-journal/v1",
                "state": "released",
            }
        if previous is not None and p.instant(began) < p.instant(previous["body"]["completed_at"]):
            raise p.PolicyError("P4_CASE_RECEIPT_CHRONOLOGY_INVALID")
        p.validate_schema("p4-qualification-case-receipt", {"body": body, "signature": "0" * 128})
        atomic_record(fd, case_id + ".draft.json", body, limit=CASE_RECEIPT_LIMIT)
        if managed_reservation is not None and result == "passed":
            managed_reservation.release()
    return {"case_id": case_id, "disposition": result, "draft_digest": p.digest(body),
            "qualification_granted": False, "execution_authorization": False}


def exact_resource_payload(value, proof, peaks):
    """Bind sampled resource evidence to the exact-allocation v2 contract."""
    if not isinstance(value, dict):
        raise p.PolicyError("P4_CASE_EXACT_RESOURCE_SHAPE_INVALID")
    result = {
        key: item for key, item in value.items()
        if key not in {"coverage_status", "service_enforcement_status",
                       "kernel_enforced"}
    }
    result.update(
        schema_version="pocketlab-lite.p4-case-resources/v2",
        filesystem_peak_status="exact_virtual_fixed_block",
        allocation_evidence=proof,
        **{name + "_peak_bytes": peak for name, peak in peaks.items()},
    )
    return result


def receipt_evidence_payload(value):
    """Remove bounded runner diagnostics before immutable receipt publication."""
    if not isinstance(value, dict):
        raise p.PolicyError("P4_CASE_EVIDENCE_PAYLOAD_INVALID")
    return {key: item for key, item in value.items()
            if key not in {"reason_codes", "diagnostic_records"}}


def independent_key(root, path, executor_id):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    path = Path(path)
    if not path.is_absolute() or path.is_relative_to(root):
        raise p.PolicyError("P4_CASE_INDEPENDENT_SIGNER_REQUIRED")
    with absolute_dir(path.parent) as fd:
        require_private(fd)
        raw = read_bounded(fd, path.name, 32)
    if len(raw) != 32:
        raise p.PolicyError("P4_CASE_INDEPENDENT_SIGNER_REQUIRED")
    key = Ed25519PrivateKey.from_private_bytes(raw)
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    if hashlib.sha256(public).hexdigest() != executor_id:
        raise p.PolicyError("P4_CASE_EXECUTOR_UNTRUSTED")
    return key, public.hex()


def sign_case(root, review, draft, key_path, output, *, intent,
              evidence_output=None):
    _, binding, catalog, scope = reviewed(root, review)
    p.validate_schema("p4-qualification-case-receipt", {"body": draft, "signature": "0" * 128})
    case = _case(catalog, scope, draft["case_id"])
    if (intent != "sign-case:" + p.digest(draft) or draft["binding"] != binding
            or draft["qualification_run_id"] != review["qualification_run_id"]
            or draft["source_head"] != review["source_head"] or draft["source_tree"] != review["source_tree"]
            or draft["executor_id"] != review["executor_id"]
            or draft["definition_digest"] != p.digest(case)
            or draft["evidence_payload_digest"] != p.digest(draft["evidence_payload"])):
        raise p.PolicyError("P4_CASE_EXPLICIT_REVIEW_REQUIRED")
    budget = cases.resource_limits(case, binding=binding)
    accounting_client = accounting_client_for(root, review, budget)
    cases.verify_fixture(draft, case, binding,
                         accounting_authority=review.get("accounting_authority"),
                         accounting_client=accounting_client)
    if draft["result"] != "passed":
        raise p.PolicyError("P4_CASE_QUALIFICATION_NOT_PASSED")
    exact = budget.get("exact_storage_required", False)
    measured = draft["evidence_payload"].get("resources")
    cfg = allocation.config(review) if exact else None
    lifecycle = cases.lifecycle_lane(case)
    if lifecycle is not None:
        _, action = lifecycle
        import dev_storage_qualification_authority as qualification
        lifecycle_observation = draft.get("lifecycle_observation")
        accounting_context = cases._actual_accounting_expected(
            draft, case, binding, measured)
        cases.verify_resources(
            measured, budget, accounting_context=accounting_context,
            lifecycle_observation=lifecycle_observation,
            accounting_authority=review.get("accounting_authority"),
            accounting_client=accounting_client)
        context_path = os.environ.get("POCKETLAB_P4_QUALIFICATION_CONTEXT")
        archive_root = os.environ.get("POCKETLAB_P4_QUALIFICATION_ARCHIVE_ROOT")
        if not context_path or not archive_root or evidence_output is None:
            raise p.PolicyError("P4_CASE_LIFECYCLE_SIGNER_READBACK_REQUIRED")
        evidence_output = Path(evidence_output)
        if (not evidence_output.is_absolute()
                or evidence_output.is_relative_to(root)):
            raise p.PolicyError("P4_CASE_EVIDENCE_DIRECTORY_REQUIRED")
        with absolute_dir(evidence_output) as evidence_fd:
            require_private(evidence_fd)
        context = p.load_json(context_path, limit=32 * 1024)
        qualification.verify(context, root=root, expected={
            "producer_id": binding["producer_id"],
            "artifact_class": binding["artifact_class"],
            "profile_id": binding["profile_id"], "action": action,
            "producer_run_id": lifecycle_observation["producer_run_id"],
            "artifact_generation": lifecycle_observation["artifact_generation"],
        })
        if context["body"].get("accounting_authority") != review.get("accounting_authority"):
            raise p.PolicyError("P4_ACCOUNTING_AUTHORITY_CONTEXT_CHANGED")
        actual_accounting.verify_terminal_readback(
            measured["accounting"], root=root, archive_root=archive_root,
            output=actual_accounting.observation_root(evidence_output),
            context_parent=Path(context_path).parent)
    else:
        cases.verify_resources(measured, budget,
            context=draft.get("synthetic_observation", {}).get("context"),
            allocation_key=cfg["public_key"] if exact else None)
    if cases.synthetic_lane(case):
        from dev_storage_synthetic_case import readback
        from dev_storage_archive import assert_disjoint_local
        output = Path(output)
        if not output.is_absolute() or output.is_relative_to(root):
            raise p.PolicyError("P4_CASE_EVIDENCE_DIRECTORY_REQUIRED")
        with absolute_dir(output) as evidence_fd, absolute_dir(root) as repo_fd:
            require_private(evidence_fd)
            assert_disjoint_local(evidence_fd, output, repo_fd, root)
        case_review = {**review, "case_id": case["case_id"]}
        if exact:
            proof = measured["allocation_evidence"]
            terminal = allocation.request(root, cfg, allocation.scope(review), "read-terminal")
            if (terminal["body"]["value"] != proof["finish"]["body"]["value"]
                    or terminal["body"]["mount_identity"] != proof["finish"]["body"]["mount_identity"]):
                raise p.PolicyError("P4_ALLOCATION_RESPONSE_CHANGED")
            with allocation.binding(cfg, allocation.scope(review), proof["begin"]):
                observation = readback(Path(cfg["mount"]) / "output", case_review)
        else:
            observation = readback(output, case_review)
        if observation != draft["synthetic_observation"]:
            raise p.PolicyError("P4_CASE_SYNTHETIC_OBSERVATION_CHANGED")
    if lifecycle is not None:
        lane, action = lifecycle
        from dev_storage_lifecycle_effects import observe, observe_recovery
        import dev_storage_recovery as recovery
        from dev_storage_real_case import preserved_artifacts
        from dev_storage_real_lifecycle_case import preservation_envelope
        from dev_storage_receipts import open_store
        observation = draft.get("lifecycle_observation")
        archive_root = os.environ.get("POCKETLAB_P4_QUALIFICATION_ARCHIVE_ROOT")
        if not isinstance(observation, dict) or not archive_root:
            raise p.PolicyError("P4_CASE_LIFECYCLE_SIGNER_READBACK_REQUIRED")
        baseline = observation.get("independent_baseline")
        before_preserved = observation.get("preservation_baseline")
        if not isinstance(baseline, dict) or not isinstance(before_preserved, dict):
            raise p.PolicyError("P4_CASE_LIFECYCLE_SIGNER_READBACK_REQUIRED")
        items = before_preserved.get("items")
        if not isinstance(items, list):
            raise p.PolicyError("P4_CASE_LIFECYCLE_PRESERVATION_INVALID")
        runs = {base: set() for base, *_ in __import__("dev_storage_real_case").namespaces_for(lane)}
        for item in items:
            runs[item["namespace"]].add(item["run_id"])
        after_items = preserved_artifacts(root, lane, runs, consumer_id=None)
        after_preserved = preservation_envelope(after_items, boundary=before_preserved["boundary"])
        if after_preserved != observation.get("preservation_terminal"):
            raise p.PolicyError("P4_CASE_LIFECYCLE_PRESERVATION_CHANGED")
        with open_store(root) as store:
            _, plan = store.load_approval(observation["plan_id"])
            if action == "recover":
                original_id = plan["details"]["recovery"]["original_id"]
                _, original_plan = store.load_approval(original_id)
                linked = recovery.linked_record(store, original_id)
                effective = recovery.effective_receipt(store, original_id)
                current = observe_recovery(
                    root, original_plan, plan, effective, linked,
                    archive_root=archive_root, preserved=before_preserved,
                    preserved_after=after_preserved, independent_before=baseline)
            else:
                receipt = store.read_effective_receipt(observation["operation_id"])
                current = observe(root, plan, receipt, archive_root=archive_root,
                                  preserved=before_preserved,
                                  preserved_after=after_preserved,
                                  independent_before=baseline,
                                  require_independent=True)
        publication = observation.get("publication_observation")
        if (not isinstance(publication, dict)
                or p.digest(publication) != observation.get("publication_observation_digest")
                or publication.get("producer") != observation.get("producer_id")
                or publication.get("source_head") != observation.get("source_head")
                or not any(row.get("run_id") == observation.get("producer_run_id")
                           and row.get("artifact_class") == observation.get("artifact_class")
                           and row.get("profile_id") == observation.get("profile_id")
                           for row in publication.get("artifacts", []) if isinstance(row, dict))):
            raise p.PolicyError("P4_CASE_LIFECYCLE_PUBLICATION_OBSERVATION_CHANGED")
        current["publication_observation_digest"] = observation["publication_observation_digest"]
        compare = ("operation_id", "plan_id", "receipt_digest", "artifact_id",
                   "producer_id", "producer_run_id", "artifact_class", "profile_id",
                   "action", "effect", "source_state", "destination_state",
                   "source_before", "source_after", "member_digest",
                   "destination_identity", "preservation_status",
                   "preservation_before_digest", "preservation_after_digest",
                   "preservation_complete", "independent_before_digest",
                   "independent_after_digest", "publication_observation_digest")
        if any(current.get(key) != observation.get(key) for key in compare):
            raise p.PolicyError("P4_CASE_LIFECYCLE_OBSERVATION_CHANGED")
    lane = cases.real_lane(case)
    if lane is not None:
        from dev_storage_real_case import readback, preserved_artifacts, namespaces_for
        fixture = draft["fixture_observation"]
        preservation = fixture["preservation"]
        published = {k: v for k, v in fixture.items() if k != "preservation"}
        if readback(root, lane, [a["run_id"] for a in fixture["artifacts"]],
                    review["source_head"]) != published:
            raise p.PolicyError("P4_CASE_REAL_FIXTURE_CHANGED")
        runs = {base: set() for base, *_ in namespaces_for(lane)}
        for row in preservation["before"]:
            runs[row["namespace"]].add(row["run_id"])
        if preserved_artifacts(root, lane, runs) != preservation["before"]:
            raise p.PolicyError("P4_REAL_CASE_PROTECTED_ARTIFACT_CHANGED")
    key, _ = independent_key(root, key_path, review["executor_id"])
    signed = {"body": draft, "signature": key.sign(p.canonical(draft)).hex()}
    output = Path(output)
    if not output.is_absolute() or output.is_relative_to(root):
        raise p.PolicyError("P4_CASE_EVIDENCE_DIRECTORY_REQUIRED")
    with absolute_dir(output) as fd:
        require_private(fd)
        atomic_record(fd, draft["case_id"] + ".signed.json", signed,
                      schema="p4-qualification-case-receipt", limit=CASE_RECEIPT_LIMIT)
    return {"receipt_digest": p.digest(signed), "qualification_granted": False}


def assemble(root, review, signed_dir, key_path, output, *, intent):
    _, binding, catalog, _ = reviewed(root, review)
    lifecycle_cases = [case for case in catalog["cases"]
                       if case["case_id"] in {
                           row["case_id"] for row in catalog["cases"]
                       } and cases.lifecycle_lane(case) is not None]
    accounting_client = None
    if lifecycle_cases:
        accounting_client = accounting_client_for(
            root, review, cases.resource_limits(lifecycle_cases[0], binding=binding))
    required = cases.required_cases(binding, catalog)
    signed_dir = Path(signed_dir)
    output = Path(output)
    if (not signed_dir.is_absolute() or signed_dir.is_relative_to(root)
            or not output.is_absolute() or output.is_relative_to(root)):
        raise p.PolicyError("P4_CASE_EVIDENCE_DIRECTORY_REQUIRED")
    with absolute_dir(signed_dir) as fd:
        require_private(fd)
        receipts = [record(fd, case_id + ".signed.json", "p4-qualification-case-receipt",
                           limit=CASE_RECEIPT_LIMIT) for case_id in required]
    ordered, previous = [], None
    while receipts:
        found = [item for item in receipts if item["body"]["previous_receipt"] == previous]
        if len(found) != 1:
            raise p.PolicyError("P4_CASE_RECEIPT_CHAIN_CONFLICT")
        item = found[0]
        receipts.remove(item)
        ordered.append(item)
        previous = p.digest(item)
    bundle = {"schema_version": "pocketlab-lite.p4-qualification-case-bundle/v1",
              "qualification_run_id": review["qualification_run_id"], "receipts": ordered}
    if intent != "sign-manifest:" + p.digest(bundle):
        raise p.PolicyError("P4_CASE_EXPLICIT_REVIEW_REQUIRED")
    key, public = independent_key(root, key_path, review["executor_id"])
    rows = cases.group_rows(ordered)
    at = now_utc()
    body = {"schema_version": cases.VERSION, "key_id": review["executor_id"], "binding": binding,
            "source_head": review["source_head"], "source_tree": review["source_tree"],
            "qualification_run_id": review["qualification_run_id"], "case_catalog_digest": p.digest(catalog),
            "executor_id": review["executor_id"], "issued_at": at,
            "expires_at": p.utc((p.instant(at) + timedelta(days=1)).isoformat()),
            "origin": "independent-qualification", "scenarios": rows, "manifest_digest": p.digest(rows)}
    envelope = {"body": body, "signature": "0" * 128}
    cases.verify_bundle(
        root, envelope, bundle, binding,
        {"key_id": review["executor_id"], "key": public}, at,
        accounting_authority=review.get("accounting_authority"),
        accounting_client=accounting_client)
    envelope["signature"] = key.sign(p.canonical(body)).hex()
    with absolute_dir(output) as fd:
        require_private(fd)
        atomic_record(fd, "case-bundle.json", bundle, schema="p4-qualification-case-bundle",
                      limit=cases.MAX_BUNDLE)
        atomic_record(fd, "qualification-envelope.json", envelope,
                      schema="p4-qualification-evidence", limit=32 * 1024)
    return {"manifest_digest": p.digest(envelope), "qualification_granted": False,
            "execution_authorization": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("collect", "sign-case", "assemble"))
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--intent", required=True)
    parser.add_argument("--case-id")
    parser.add_argument("--real-producer", action="store_true")
    parser.add_argument("--previous-receipt", type=Path)
    parser.add_argument("--draft", type=Path)
    parser.add_argument("--key", type=Path)
    parser.add_argument("--signed-dir", type=Path)
    args = parser.parse_args()
    try:
        review = p.load_json(args.review, limit=16 * 1024)
        if args.command == "collect":
            if not args.case_id or args.draft or args.key or args.signed_dir:
                raise p.PolicyError("P4_CASE_SELECTOR_UNSUPPORTED")
            previous = p.load_json(args.previous_receipt, limit=CASE_RECEIPT_LIMIT) if args.previous_receipt else None
            result = collect(p.ROOT, review, args.case_id, args.output, intent=args.intent, previous=previous, real_producer=args.real_producer)
        elif args.command == "sign-case":
            if args.real_producer or not args.draft or not args.key or args.case_id or args.previous_receipt or args.signed_dir:
                raise p.PolicyError("P4_CASE_SELECTOR_UNSUPPORTED")
            result = sign_case(p.ROOT, review, p.load_json(args.draft, limit=CASE_RECEIPT_LIMIT), args.key,
                               args.output, intent=args.intent,
                               evidence_output=args.draft.parent)
        else:
            if args.real_producer or not args.signed_dir or not args.key or args.case_id or args.previous_receipt or args.draft:
                raise p.PolicyError("P4_CASE_SELECTOR_UNSUPPORTED")
            result = assemble(p.ROOT, review, args.signed_dir, args.key, args.output, intent=args.intent)
        print(p.canonical(result).decode())
        return 0 if result.get("disposition", "passed") == "passed" else 2
    except (OSError, ValueError, KeyError, TypeError, ImportError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("P4 case workflow blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
