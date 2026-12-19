#!/usr/bin/env python3
"""Discovery-first, idempotent QL-I/QTC host preparation owner.

This command separates observations from preparation.  It can perform only
bounded unprivileged preparation in a future authorized run; administrator
identity, protected policy, egress enforcement, signer custody and C3 service
installation are represented as one consolidated prerequisite rather than a
collection of ad-hoc sudo commands.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import platform
import shutil
import stat
import sys

import dev_storage_policy as p
from dev_storage_r01_live_policy import POLICY_PATH, load, readiness, require_complete_qli_policy
from dev_storage_r01_live_status import git, oid
import qualification_os_prerequisites as os_prerequisites
from qualification_cli import render_snapshot, with_guidance


class SetupError(ValueError):
    pass


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _source(root: Path) -> dict:
    try:
        return {"commit": oid(git(root, "rev-parse", "HEAD")),
                "tree": oid(git(root, "rev-parse", "HEAD^{tree}")),
                "branch": git(root, "symbolic-ref", "--short", "HEAD"),
                "dirty": bool(git(root, "status", "--porcelain"))}
    except (OSError, ValueError, TypeError):
        return {"commit": None, "tree": None, "branch": None, "dirty": None}


def _capacity(path: Path) -> dict:
    try:
        usage = shutil.disk_usage(path)
        fs = os.statvfs(path)
        return {"free_bytes": usage.free, "free_inodes": fs.f_favail,
                "filesystem_bytes": usage.total, "filesystem_inodes": fs.f_files,
                "status": "observed"}
    except OSError:
        return {"free_bytes": None, "free_inodes": None, "status": "unavailable"}


def _path_observation(path: Path, *, owner: int | None = None) -> dict:
    try:
        if path.is_symlink():
            return {"present": True, "symlink": True, "owner_expected": False,
                    "mode_private": False, "path_digest": p.digest(str(path))}
        info = path.stat()
    except OSError:
        return {"present": False, "path_digest": p.digest(str(path))}
    return {"present": True, "regular": stat.S_ISREG(info.st_mode),
            "directory": stat.S_ISDIR(info.st_mode), "socket": stat.S_ISSOCK(info.st_mode),
            "owner_expected": owner is None or info.st_uid == owner,
            "mode_private": not bool(stat.S_IMODE(info.st_mode) & 0o022),
            "path_digest": p.digest(str(path))}


def discover(root: Path) -> dict:
    root = root.expanduser().resolve(strict=True)
    report = {
        "schema_version": "pocketlab-lite.qli-host-readiness/v1",
        "observed_at": _utc(), "source": _source(root),
        "platform": {"system": platform.system(), "release": platform.release(),
                     "machine": platform.machine(), "termux": bool(os.environ.get("TERMUX_VERSION"))},
        "workspace": {"path_digest": p.digest(str(root)), "capacity": _capacity(root)},
        "policy": {"path_digest": p.digest(str(POLICY_PATH)), "status": "unavailable"},
        "os_prerequisites": os_prerequisites.status(),
        "identities": {}, "authority": {}, "egress": {}, "c3": {}, "credentials": {},
        "qtc": {}, "candidate_eligibility": {},
        "host_changes_applied": False, "execution_authorization": False,
        "production_access": False, "required_admin_action": None,
        "status": "blocked", "reason_codes": [], "sanitized": True,
    }
    if report["os_prerequisites"].get("status") != "OS_PREREQUISITES_READY":
        report["reason_codes"].extend(report["os_prerequisites"].get("reason_codes") or
                                      ["OS_PREREQUISITE_REQUIRED"])
    try:
        from qualification_host_enrollment import status as enrollment_status
        report["qtc"]["enrollment"] = enrollment_status()
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        report["qtc"]["enrollment"] = {
            "status": "ENROLLMENT_STATUS_UNAVAILABLE",
            "reason_codes": [str(exc) or "QTC_ENROLLMENT_STATUS_UNAVAILABLE"],
            "production_access": False,
            "qualification_execution": "not_started",
            "sanitized": True,
        }
    try:
        policy, policy_digest = load()
        report["policy"] = {"status": "loaded", "digest": policy_digest,
                             "revision": policy.get("policy_revision"),
                             "authority_epoch": policy.get("authority_epoch"),
                             "delegation_revision": policy.get("delegation_revision")}
        try:
            require_complete_qli_policy(policy)
        except (OSError, ValueError) as exc:
            report["reason_codes"].append(str(exc) or "QLI_ADMINISTRATOR_POLICY_INCOMPLETE")
        authority = policy.get("authority") or {}
        report["identities"] = {"executor_uid": policy.get("executor_uid"),
                                "signer_uid": authority.get("signer_service_uid"),
                                "client_uid": authority.get("client_uid"),
                                "separate": authority.get("signer_service_uid") not in {None, os.geteuid()}}
        report["authority"] = {
            "socket": _path_observation(Path(authority["signer_socket"]), owner=authority.get("signer_service_uid"))
            if authority.get("signer_socket") else {"present": False},
            "runtime_observer_socket": _path_observation(
                Path(authority["runtime_observer_socket"]),
                owner=authority.get("runtime_observer_service_uid"))
            if authority.get("runtime_observer_socket") else {"present": False},
            "ledger": _path_observation(Path(authority["ledger_path"]), owner=authority.get("signer_service_uid"))
            if authority.get("ledger_path") else {"present": False},
            "ready": False,
        }
        egress = policy.get("egress") or {}
        report["egress"] = {"launcher": _path_observation(Path(egress["launcher"])) if egress.get("launcher") else {"present": False},
                            "attestation": _path_observation(Path(egress["attestation_path"])) if egress.get("attestation_path") else {"present": False},
                            "effective": False}
        c3 = policy.get("c3") or {}
        report["c3"] = {"socket": _path_observation(Path(c3["socket"]), owner=c3.get("service_uid")) if c3.get("socket") else {"present": False},
                        "ledger": _path_observation(Path(c3["ledger_path"]), owner=c3.get("service_uid")) if c3.get("ledger_path") else {"present": False},
                        "reusable": False}
        credentials = policy.get("credentials") or {}
        report["credentials"] = {"socket": _path_observation(Path(credentials["socket"]), owner=credentials.get("service_uid")) if credentials.get("socket") else {"present": False},
                                 "roles": list(credentials.get("roles") or []), "ready": False}
        if report["policy"]["status"] == "loaded" and not report["reason_codes"]:
            try:
                from qualification_trust_capsule import discover as discover_qtc
                report["qtc"] = discover_qtc(root, policy)
                report["candidate_eligibility"] = report["qtc"].get("candidate_eligibility", {})
                if report["qtc"].get("status") != "READY_FOR_QUALIFICATION":
                    report["reason_codes"].extend(report["qtc"].get("reason_codes", []))
            except (OSError, ValueError, TypeError, KeyError) as exc:
                report["qtc"] = {"status": "INITIAL_TRUST_REQUIRED",
                                 "reason_codes": [str(exc) or "QTC_INITIAL_TRUST_REQUIRED"],
                                 "execution_authorization": False, "production_access": False,
                                 "sanitized": True}
                report["reason_codes"].append(str(exc) or "QTC_INITIAL_TRUST_REQUIRED")
            try:
                from qualification_independent_authority import discover as discover_authority
                report["authority"]["observation"] = discover_authority(policy, root)
                report["authority"]["ready"] = True
            except (OSError, ValueError, TypeError, KeyError) as exc:
                report["reason_codes"].append(str(exc) or "QLI_AUTHORITY_READINESS_UNPROVED")
            try:
                from qualification_egress import require_effective
                report["egress"]["observation"] = require_effective(policy)
                report["egress"]["effective"] = True
            except (OSError, ValueError, TypeError, KeyError) as exc:
                report["reason_codes"].append(str(exc) or "QLI_EGRESS_EFFECTIVENESS_UNPROVED")
            try:
                from qualification_anchor import discover as discover_anchor
                report["c3"]["observation"] = discover_anchor(policy, root)
                report["c3"]["reusable"] = True
            except (OSError, ValueError, TypeError, KeyError) as exc:
                report["reason_codes"].append(str(exc) or "QLI_C3_READINESS_UNPROVED")
            try:
                from qualification_credentials import discover as discover_credentials
                report["credentials"]["observation"] = discover_credentials(policy, root)
                report["credentials"]["ready"] = True
            except (OSError, ValueError, TypeError, KeyError) as exc:
                report["reason_codes"].append(str(exc) or "QLI_CREDENTIAL_READINESS_UNPROVED")
        required = []
        if report["policy"]["status"] != "loaded" or report["reason_codes"]:
            required.append("administrator installs the exact root-owned QL-I policy and revision pins")
        if (not report["egress"].get("launcher", {}).get("present")
                or not report["egress"].get("attestation", {}).get("present")
                or not report["egress"].get("effective")):
            required.append("administrator provisions the pinned host egress launcher and fresh containment attestation")
        if not report["authority"].get("ready"):
            required.append("administrator starts the purpose-limited independent signer and protected runtime readback services with their protected ledgers and sockets")
        if not report["c3"].get("socket", {}).get("present") or not report["c3"].get("reusable"):
            required.append("administrator starts or exposes the approved independent C3 anchor service")
        if not report["credentials"].get("socket", {}).get("present") or not report["credentials"].get("ready"):
            required.append("administrator exposes the approved role-specific credential custodian")
        if report.get("qtc", {}).get("status") != "READY_FOR_QUALIFICATION":
            required.append("administrator establishes the independently approved QTC bundle, standing policy and fixed reconciliation service")
        if report["os_prerequisites"].get("status") != "OS_PREREQUISITES_READY":
            required.insert(0, "run the one-time bounded OS prerequisite task before Owner package preparation")
        if required:
            report["required_admin_action"] = {
                "action": "qli-admin-preparation",
                "steps": required,
                "source_controlled_entrypoint": "scripts/dev/lite/qualification_host_setup.py",
                "candidate_can_not_self_approve": True,
                "no_broad_sudo_or_root_shell": True,
                "qtc_request_operation": "qualification_host_admin.py request-reconcile",
            }
        else:
            try:
                readiness(root, policy)
                report["status"] = "ready_for_qualification"
            except (OSError, ValueError, TypeError, KeyError) as exc:
                report["reason_codes"].append(str(exc) or "QLI_HOST_READINESS_UNPROVED")
    except (OSError, ValueError, TypeError, KeyError) as exc:
        report["reason_codes"].append(str(exc) or "QLI_ADMINISTRATOR_POLICY_REQUIRED")
        report["required_admin_action"] = {"action": "qli-admin-preparation",
            "steps": ["install the independently reviewed protected QL-I policy and trust services"],
            "candidate_can_not_self_approve": True, "no_broad_sudo_or_root_shell": True}
    try:
        from qualification_host_enrollment import status as enrollment_status
        report["qtc"]["enrollment"] = enrollment_status()
    except (OSError, ValueError, TypeError, KeyError, ImportError) as exc:
        report["qtc"]["enrollment"] = {
            "status": "ENROLLMENT_STATUS_UNAVAILABLE",
            "reason_codes": [str(exc) or "QTC_ENROLLMENT_STATUS_UNAVAILABLE"],
            "production_access": False,
            "qualification_execution": "not_started",
            "sanitized": True,
        }
    if report["status"] != "ready_for_qualification":
        report["status"] = "blocked"
    report["reason_codes"] = sorted(set(report["reason_codes"]))
    return with_guidance(report)


def prepare_unprivileged(root: Path, report: dict) -> dict:
    """Return a bounded preparation result; never installs privileged state."""
    if report.get("status") != "ready_for_qualification":
        return {**report, "preparation": "blocked", "host_changes_applied": False,
                "next_action": (report.get("qtc", {}).get("status")
                                 if report.get("qtc") else "perform_the_single_consolidated_administrator_action")}
    # Only the run-state namespace is executor-owned.  Creating this one
    # private child is the complete unprivileged preparation; policy, egress,
    # signer, C3 and credential custody remain administrator-owned.
    try:
        policy, _ = load()
        evidence_root = Path(policy["evidence_root"])
        if evidence_root.is_symlink() or not evidence_root.is_dir():
            raise SetupError("QLI_EVIDENCE_ROOT_CUSTODY_INVALID")
        evidence_info = evidence_root.lstat()
        if (not stat.S_ISDIR(evidence_info.st_mode) or evidence_info.st_nlink < 2
                or evidence_info.st_uid != os.geteuid()
                or evidence_info.st_mode & 0o077):
            raise SetupError("QLI_EVIDENCE_ROOT_CUSTODY_INVALID")
        run_root = evidence_root / "qli-runs"
        changed = False
        if run_root.exists() or run_root.is_symlink():
            if run_root.is_symlink() or not run_root.is_dir():
                raise SetupError("QLI_RUN_STATE_PATH_INVALID")
        else:
            run_root.mkdir(mode=0o700)
            changed = True
        info = run_root.stat()
        if (info.st_uid != os.geteuid() or info.st_nlink < 2
                or not stat.S_ISDIR(info.st_mode)
                or info.st_mode & 0o077):
            raise SetupError("QLI_RUN_STATE_CUSTODY_INVALID")
    except (OSError, KeyError, TypeError, ValueError) as exc:
        return {**report, "preparation": "blocked", "host_changes_applied": False,
                "next_action": "repair_the_run_state_custody_through_the_approved_boundary",
                "reason_codes": sorted(set([*(report.get("reason_codes") or []), str(exc)]))}
    return {**report, "preparation": "prepared_unprivileged" if changed else "already_ready",
            "host_changes_applied": changed,
            "next_action": "start_the_exact_qualified_run"}


def render(report: dict) -> None:
    qtc = report.get("qtc") or {}
    enrollment = qtc.get("enrollment") or {}
    render_snapshot(report, title="Pocket Lab Lite Qualification Host",
                    subtitle="QL-I and Autonomous Qualification Trust Capsule readiness",
                    rows=(
        ("Status", report.get("status", "blocked")),
        ("Native Linux filesystem", report.get("workspace", {}).get("capacity", {}).get("status", "unavailable")),
        ("Native OS prerequisites", report.get("os_prerequisites", {}).get("status", "not observed")),
        ("Independent provisioning", qtc.get("standing_policy", {}).get("status", "not established")),
        ("Enrollment", enrollment.get("status", "not observed")),
        ("Trusted software", qtc.get("trusted_installation", {}).get("status", "not established")),
        ("Independent signer", "ready" if report.get("authority", {}).get("ready") else "not established"),
        ("C3 trust infrastructure", "ready" if report.get("c3", {}).get("reusable") else "not established"),
        ("Network containment", "ready" if report.get("egress", {}).get("effective") else "not established"),
        ("Exact-source authorization", report.get("candidate_eligibility", {}).get("status", "not established")),
        ("Reason codes", ", ".join(report.get("reason_codes") or []) or "none"),
        ("Production access", "denied"),
        ("Execution state", report.get("qualification_execution", "not_started")),
    ))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--prepare-unprivileged", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = discover(Path(__file__).resolve().parents[3])
        if args.prepare_unprivileged:
            report = prepare_unprivileged(Path(__file__).resolve().parents[3], report)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        report = {"status": "blocked", "reason_codes": [str(exc) or "QLI_HOST_SETUP_BLOCKED"],
                  "execution_authorization": False, "production_access": False}
    if args.json:
        print(p.canonical(report).decode())
    else:
        render(report)
    return 0 if report.get("status") == "ready_for_qualification" else 2


if __name__ == "__main__":
    raise SystemExit(main())
