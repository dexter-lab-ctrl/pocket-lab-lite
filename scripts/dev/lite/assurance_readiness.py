"""Read-only release-readiness and continuous-qualification projection.

This module consumes the existing assurance plan/catalog and exposes a small
typed decision-support model. It never dispatches a task, reads a caller
selected path, contacts a device, changes evidence, or grants authority. An
explicit ``--ci-run`` selector may perform one bounded authenticated GitHub
Actions read through ``gh api``; ordinary views remain offline.
"""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import subprocess
from urllib.parse import urlsplit

from assurance_ci import api as _github_api
from assurance_owners import OWNER_SELECTOR
from assurance_catalog import CI, DOCS, LANES, PREFIX, ROOT, RELEASE_REQUIREMENTS
from assurance_doctor import READ_ERRORS, capacity
from assurance_plan import INTENTS, JOBS, build as build_plan, schema
from assurance_source import DIGEST, MAX_REPORT, SHA, canonical, decode, digest, git, read, workspace

SCHEMA_VERSION = "assurance-readiness/v1"
RECEIPT_SCHEMA = "assurance-readiness-receipt/v1"
COMMANDS = ("readiness", "readiness:explain", "readiness:checklist", "readiness:compare")
EXPORT_ROOT = Path.home() / ".codex-reports" / "pocket-lab-lite-readiness"
MAX_OBLIGATIONS = 256
MAX_CHECKLIST = 128
MAX_HISTORY = 16
MAX_CI_RESPONSE = 2_000_000
CI_TIMEOUT_SECONDS = 12
CI_RUN_SELECTOR = re.compile(r"[0-9]{1,20}")
CI_WORKFLOW_NAME = "Pocket Lab Lite quality"
CI_JOB_SCOPE = {
    "isolated-devpc-qualification": ("Run full isolated candidate qualification",),
    "quick-and-docs": ("Generate and check contracts and docs", "Quick Lite gate and Storybook"),
    "ui-performance-qualification": ("Qualify UI performance contract",),
}
OWNER_OBLIGATIONS = {"controller": "lane:controller", "isolated": "lane:isolated"}

DECISIONS = (
    "READY FOR SCOPED OWNER REVIEW",
    "NOT READY — FAILED",
    "NOT READY — INCOMPLETE/BLOCKED",
    "UNKNOWN",
)
STATUSES = (
    "VERIFIED", "FAILED", "BLOCKED", "MISSING", "STALE", "INCOMPATIBLE",
    "PARTIAL", "ENVIRONMENT_PARTIAL", "DEFERRED", "NOT_APPLICABLE",
    "NOT_ASSESSED", "REVIEW_NEEDED", "UNKNOWN",
)
EVIDENCE_KINDS = ("none", "fixture", "receipt", "ci", "artifact", "observation")

REASONS = {
    "SOURCE_IDENTITY_VERIFIED": "Exact base, candidate, tree and clean checkout are observed.",
    "CANDIDATE_IDENTITY_UNKNOWN": "A required source identity could not be resolved.",
    "CANDIDATE_DIRTY": "The candidate checkout is dirty; this assessment cannot bind to a release candidate.",
    "CANDIDATE_CHECKOUT_MISMATCH": "The requested candidate is not the current checkout.",
    "CANDIDATE_HISTORY_INCOMPLETE": "The checkout is shallow or its source history is incomplete.",
    "PLAN_UNAVAILABLE": "The existing change-impact plan could not be constructed.",
    "PLAN_FALLBACK": "The existing planner retained a conservative fallback or unresolved input.",
    "LANE_EVIDENCE_MISSING": "No supported receipt for this lane is bound to the exact candidate.",
    "LANE_OWNER_DEFERRED": "This lane requires a separate owner or environment and remains deferred.",
    "LANE_ROUTE_UNREGISTERED": "The catalog route is not currently registered by its Task owner.",
    "CI_RECEIPT_UNAVAILABLE": "No supported hosted CI receipt is available for the exact candidate and checkout.",
    "CI_CHECKOUT_MISMATCH": "The hosted job receipt does not prove the exact candidate checkout.",
    "CI_ATTEMPT_FAILED": "A required CI attempt failed; later attempts do not erase that history.",
    "CI_ATTEMPT_INCOMPLETE": "The required CI attempt history is incomplete or ambiguous.",
    "CI_LOOKUP_UNAVAILABLE": "The explicit authenticated CI observation was unavailable; no copied status was accepted.",
    "CI_REPOSITORY_MISMATCH": "The CI run belongs to a different repository than the configured origin.",
    "CI_RUN_BINDING_INVALID": "The run does not match the selected PR and base or exact main candidate.",
    "CI_RUN_NOT_FOUND": "The selected CI run was not found through the authenticated repository owner.",
    "CI_WORKFLOW_MISMATCH": "The CI run is not the repository's current bounded quality workflow.",
    "CI_ARTIFACT_INVALID": "The run lacks a verifiable, current job artifact or checkout binding.",
    "PR_INTEGRATION_VERIFIED": "The actual merge checkout passed the integration checks only.",
    "CI_JOB_MISSING": "A required CI job is absent from the selected run.",
    "CI_SCOPE_INCOMPLETE": "The required CI job did not expose its declared terminal gate step.",
    "CI_API_MALFORMED": "The authenticated CI response was malformed or exceeded the bounded contract.",
    "OWNER_CONFLICT": "Selected owners disagree or have overlapping attempts. Inspect both original records.",
    "OWNER_SELECTOR_INVALID": "The owner selector is not one of the fixed supported owner roots.",
    "OWNER_REPORT_UNAVAILABLE": "The fixed owner report could not be read or adapted.",
    "OWNER_SOURCE_MISMATCH": "The retained owner report is not bound to the exact candidate and tree.",
    "OWNER_SCOPE_INCOMPLETE": "The retained owner report is partial and cannot satisfy its lane.",
    "EVIDENCE_FIELD_MISSING": "A mandatory positive-proof field is absent from the receipt.",
    "RELEASE_ARTIFACT_MISSING": "No current admissible release artifact receipt is available.",
    "ARTIFACT_BINDING_INVALID": "The artifact is not bound to the exact source candidate and tree.",
    "ARTIFACT_DIGEST_MISSING": "Artifact identity is absent; a source digest cannot substitute for bytes.",
    "SECURITY_RECEIPT_UNAVAILABLE": "Security coverage is not assessed by an exact supported receipt.",
    "SECURITY_COVERAGE_INCOMPLETE": "Security contributors or applicable controls remain unassessed.",
    "SECURITY_REVIEW_ONLY": "A review proposal is advisory and is not a verified mitigation or acceptance.",
    "OWNER_ONLY_DEFERRED": "The requirement belongs to a separate Owner or physical/runtime authority.",
    "OWNER_APPROVAL_MISSING": "Independent Owner approval is not present; M10 cannot create it.",
    "STORAGE_ACCOUNTING_INCOMPLETE": "Storage accounting is incomplete; capacity observations do not prove reclamation.",
    "STORAGE_OBSERVATION_ONLY": "The current capacity observation is not an admission or execution receipt.",
    "NO_SUPPORTED_HISTORY": "No digest-addressed M10 export was supplied for comparison.",
    "HISTORY_INCOMPARABLE": "The two reports do not share compatible candidate, profile or policy identity.",
    "EVIDENCE_MALFORMED": "The evidence object is not a supported bounded receipt.",
    "EVIDENCE_SCHEMA_INCOMPATIBLE": "The evidence schema is not the supported readiness receipt schema.",
    "EVIDENCE_EXPIRY_INVALID": "The evidence expiry value is malformed or cannot be evaluated.",
    "EVIDENCE_TARGET_MISMATCH": "The receipt target does not match the obligation scope.",
    "EVIDENCE_BINDING_INVALID": "The receipt is not bound to the exact candidate, profile or timestamp.",
    "EVIDENCE_DIGEST_INVALID": "The receipt digest or reference is malformed.",
    "EVIDENCE_REFERENCE_INVALID": "The receipt reference is not a bounded digest.",
    "EVIDENCE_VERIFIED": "The supported receipt is complete and compatible with the obligation.",
    "EVIDENCE_FAILED": "The supported receipt records a confirmed failure.",
    "EVIDENCE_INCOMPLETE": "The receipt is partial and cannot satisfy the obligation.",
    "EVIDENCE_STALE": "The receipt is expired or explicitly stale for this as-of time.",
    "EVIDENCE_REVIEW_REQUIRED": "The observation is a review proposal and not a verified resolution.",
    "HISTORY_NOT_FOUND": "The selected private readiness report was not found or failed custody checks.",
}

OWNER_ONLY_KINDS = {"native", "lifecycle", "approval"}


def _reason(code):
    return REASONS.get(code, "The requirement needs review under its owning contract.")


def _now(value=None):
    current = value or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    return current.astimezone(timezone.utc)


def parse_as_of(value=None, *, now=None):
    """Validate an explicit UTC as-of value without silently accepting future time."""
    current = _now(now)
    if value is None or value == "":
        return current.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    if not isinstance(value, str) or len(value) > 35 or not value.endswith("Z"):
        raise ValueError("AS_OF_INVALID")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError("AS_OF_INVALID") from exc
    if parsed.tzinfo is None or parsed > current:
        raise ValueError("AS_OF_FUTURE")
    return parsed.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _timestamp(value, *, as_of):
    if not isinstance(value, str) or not value.endswith("Z"):
        return None
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        return None
    return parsed if parsed <= datetime.fromisoformat(as_of[:-1] + "+00:00") else None


def _empty_evidence(status="NOT_ASSESSED", *, reason=None, kind="none", absent_fields=None):
    return {
        "status": status,
        "kind": kind if kind in EVIDENCE_KINDS else "none",
        "reference": None,
        "digest": None,
        "candidate_commit": None,
        "candidate_tree": None,
        "profile": None,
        "target": None,
        "observed_at": None,
        "freshness": "UNKNOWN",
        "compatibility": "UNKNOWN",
        "completeness": "UNKNOWN",
        "original_outcome": None,
        "attempt": None,
        "attempt_history": [],
        "absent_fields": list(absent_fields)[:16] if absent_fields else ([reason] if reason else []),
        "terminal": "NOT_OBSERVED",
        "cleanup": "NOT_OBSERVED",
    }


def _cleanup(owner, *, terminal="NOT_OBSERVED", disposition="NOT_OBSERVED"):
    return {"owner": owner or "UNKNOWN", "terminal": terminal, "disposition": disposition}


def _next(text, route=None, *, owner_action=False, permission=False, prerequisites=()):
    if route is not None and (not isinstance(route, str) or not re.fullmatch(r"lite(?::[a-z0-9-]+)+", route)):
        route = None
    return {
        "text": text,
        "route": route,
        "owner_action": bool(owner_action),
        "permission_required": bool(permission),
        "prerequisites": sorted(set(str(x) for x in prerequisites))[:16],
    }


def _obligation(identifier, *, status, applicable, mandatory, origin, owner, scope,
                reason_code, next_action, evidence=None, profile="development",
                target="devpc", cleanup=None):
    if status not in STATUSES:
        raise ValueError("READINESS_STATUS_INVALID")
    return {
        "id": identifier,
        "status": status,
        "applicable": bool(applicable),
        "mandatory": bool(mandatory),
        "origin": str(origin)[:240],
        "owner": str(owner)[:240],
        "scope": str(scope)[:240],
        "profile": profile,
        "target": target,
        "reason_code": reason_code,
        "reason": _reason(reason_code),
        "evidence": evidence or _empty_evidence(status="NOT_ASSESSED", reason=reason_code),
        "cleanup": cleanup or _cleanup(owner),
        "next_action": next_action,
    }


def _identity_status(source):
    required = ("candidate_commit", "candidate_tree", "base_commit", "base_tree")
    if not all(isinstance(source.get(key), str) for key in required):
        return "UNKNOWN", "CANDIDATE_IDENTITY_UNKNOWN"
    if not SHA.fullmatch(source["candidate_commit"]) or not SHA.fullmatch(source["base_commit"]):
        return "UNKNOWN", "CANDIDATE_IDENTITY_UNKNOWN"
    if not SHA.fullmatch(source["candidate_tree"]) or not SHA.fullmatch(source["base_tree"]):
        return "UNKNOWN", "CANDIDATE_IDENTITY_UNKNOWN"
    if source.get("checkout") != "MATCH":
        return "INCOMPATIBLE", "CANDIDATE_CHECKOUT_MISMATCH"
    if source.get("workspace_state") != "CLEAN" or source.get("untracked"):
        return "BLOCKED", "CANDIDATE_DIRTY"
    if source.get("shallow") is not False:
        return "INCOMPATIBLE", "CANDIDATE_HISTORY_INCOMPLETE"
    return "VERIFIED", "SOURCE_IDENTITY_VERIFIED"


def _file_digest(root, path):
    try:
        return digest(read(root, path, 2_000_000))
    except READ_ERRORS:
        return None


def _fingerprints(root, plan):
    inputs = plan.get("inputs", {}) if isinstance(plan, dict) else {}
    return {
        "catalog": inputs.get("lanes") if DIGEST.fullmatch(str(inputs.get("lanes", ""))) else None,
        "policy": inputs.get("policy") if DIGEST.fullmatch(str(inputs.get("policy", ""))) else None,
        "impact": inputs.get("impact") if DIGEST.fullmatch(str(inputs.get("impact", ""))) else None,
        "schema": _file_digest(root, "contracts/assurance/readiness.schema.json"),
        "ci": digest(plan.get("ci_obligations", [])) if isinstance(plan, dict) else None,
    }


def _empty_collection():
    return {
        "mode": "OFFLINE",
        "network": "NOT_REQUESTED",
        "selectors": [],
        "sources": [],
        "errors": [],
    }


def _add_collection_error(collection, code):
    if code in REASONS and code not in collection["errors"]:
        collection["errors"].append(code)


def _github_repository(root):
    try:
        raw = git(root, "config", "--get", "remote.origin.url", limit=2048).decode("utf-8").strip()
    except READ_ERRORS:
        return None
    if raw.startswith("git@github.com:"):
        path = raw.split(":", 1)[1]
    else:
        parsed = urlsplit(raw)
        if parsed.hostname != "github.com":
            return None
        path = parsed.path.lstrip("/")
    path = path.removesuffix(".git").strip("/")
    return path if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", path) else None


def _ci_timestamp(run, as_of):
    value = run.get("updated_at") or run.get("completed_at")
    parsed = _timestamp(value, as_of=as_of)
    if parsed is None:
        raise ValueError("CI_RUN_BINDING_INVALID")
    return parsed.isoformat().replace("+00:00", "Z")


def _ci_receipt(source, intent, run_id, attempt, job, checkout_mode, workflow_digest,
                observed_at, status, reason_code, complete):
    raw_outcome = str(job.get("conclusion") or job.get("status") or "UNKNOWN").upper()
    original = {"SUCCESS": "VERIFIED", "FAILURE": "FAILED", "TIMED_OUT": "FAILED",
                "STARTUP_FAILURE": "FAILED", "CANCELLED": "CANCELLED",
                "SKIPPED": "SKIPPED"}.get(raw_outcome, raw_outcome)
    value = digest({
        "run_id": run_id, "run_attempt": attempt, "job_id": job.get("id"),
        "job_name": job.get("name"), "status": job.get("status"),
        "conclusion": job.get("conclusion"), "checkout": checkout_mode,
        "workflow": workflow_digest, "observed_at": observed_at,
    })
    return {
        "schema_version": RECEIPT_SCHEMA,
        "obligation_id": "ci:" + str(job.get("name", "")),
        "candidate_commit": source["candidate_commit"],
        "candidate_tree": source["candidate_tree"],
        "profile": intent,
        "target": "hosted",
        "status": status,
        "observed_at": observed_at,
        "attempt": attempt,
        "attempt_history": [],
        "complete": bool(complete),
        "digest": value,
        "reference": value,
        "original_outcome": original,
        "terminal": str(job.get("status", "UNKNOWN"))[:64],
        "cleanup": "NOT_APPLICABLE",
        "absent_fields": [] if status == "VERIFIED" else [reason_code],
        "reason_code": reason_code,
        "fixture": False,
    }


def _project_lane(original, intent, *, hosted=False):
    start, result = original["start"], original["result"]
    status = original["status"]
    return dict(schema_version=RECEIPT_SCHEMA, obligation_id="lane:" + start["lane"],
                candidate_commit=start["candidate"], candidate_tree=start["tree"], profile=intent,
                target="devpc", status="PARTIAL" if status == "CANCELLED" else status,
                observed_at=result["ended"], attempt=1, attempt_history=[],
                complete=status in ("VERIFIED", "FAILED"), digest=original["digest"],
                reference=original["identity"], original_outcome=status,
                terminal="INTERRUPTED" if status == "CANCELLED" else "COMPLETED",
                cleanup=result["cleanup"], fixture=False, hosted=hosted,
                counts={key: result[key] for key in ("selected", "required", "passed", "failed", "skipped", "blocked")},
                evidence_class=start["class"], producer_attempt=start["attempt"])


def _collect_ci(root, base, source, intent, as_of, run_id, expected_jobs):
    import assurance_ci as ci
    if _github_repository(root) != ci.REPO:
        raise ValueError("CI_REPOSITORY_MISMATCH")
    if not CI_RUN_SELECTOR.fullmatch(run_id) or _identity_status(source)[0] != "VERIFIED":
        raise ValueError("CI_RUN_BINDING_INVALID")
    endpoint = ci.API + "actions/runs/" + run_id
    run = _github_api(root, endpoint)
    number = ci.verify_run(root, source, run_id, run, _github_api)
    observed_at = _ci_timestamp(run, as_of)
    attempt = run["run_attempt"]
    jobs = ci.index_jobs(run, _github_api(root, endpoint + "/jobs?filter=all&per_page=100"))
    try:
        artifacts = _github_api(root, endpoint + "/artifacts?per_page=100")
    except READ_ERRORS:
        artifacts = {}
    definition = ci.definitions(root)
    evidence = {"ci": {}, "receipts": {}, "_ci_errors": {}}
    record = dict(kind="ci", owner="GitHub Actions", repository=ci.REPO,
                  reference=digest([run_id, attempt, observed_at]), observed_at=observed_at,
                  authenticated=True, candidate_commit=source["candidate_commit"],
                  candidate_tree=source["candidate_tree"], base_commit=source["base_commit"] if number else None,
                  workflow=CI_WORKFLOW_NAME, workflow_path=CI, event=run["event"],
                  head_branch="main" if number is None else None, pull_request=number,
                  scope="Hosted checkout and task members", jobs=[])
    for name in expected_jobs:
        identifier = "ci:" + name
        job = jobs.get((name, attempt))
        if not job:
            evidence["_ci_errors"][identifier] = "CI_JOB_MISSING"
            record["jobs"].append(dict(id=None, name=name, status="missing", conclusion=None,
                                       checkout="UNKNOWN", scope="MISSING", disposition="MISSING"))
            continue
        previous = [jobs.get((name, i)) for i in range(1, attempt)]
        history = [_normal_status(item.get("conclusion")) if item else "UNKNOWN" for item in previous]
        role, complete, details = "UNKNOWN", False, {}
        if job["status"] != "completed" or run["status"] != "completed":
            status, reason = "PARTIAL", "CI_ATTEMPT_INCOMPLETE"
        elif not ci.successful(job):
            status = "FAILED" if job["conclusion"] in ("failure", "timed_out", "startup_failure") else "PARTIAL"
            reason = "CI_ATTEMPT_FAILED" if status == "FAILED" else "CI_ATTEMPT_INCOMPLETE"
        elif "UNKNOWN" in history or any(not item or item["status"] != "completed" for item in previous):
            status, reason = "INCOMPATIBLE", "CI_ATTEMPT_INCOMPLETE"
        else:
            try:
                tasks = ci.verify_steps(root, job, CI_JOB_SCOPE[name])
                bundle, artifact = ci.artifact_for(root, run, job, artifacts, as_of, _github_api)
                role = ci.checkout_class(root, run, source, job, bundle, definition, _github_api)
                records = ci.verified_records(root, job, bundle, role, tasks, as_of)
                details = dict(artifact_id=str(artifact["id"]), package_digest=digest(bundle),
                               checkout_commit=bundle["source"]["checkout"],
                               checkout_tree=bundle["source"]["checkout_tree"],
                               lane_results={k: v["status"] for k, v in records.items()},
                               pending=bundle["pending"])
                complete = True
                if role == "EXACT_CANDIDATE":
                    status, reason = "VERIFIED", "EVIDENCE_VERIFIED"
                    for key, original in records.items():
                        lane = "lane:" + key
                        if lane in evidence["receipts"]:
                            evidence.setdefault("_lane_errors", {})[lane] = "OWNER_CONFLICT"
                            continue
                        evidence["receipts"][lane] = _project_lane(original, intent, hosted=True)
                else:
                    status, reason = "INCOMPATIBLE", "CI_CHECKOUT_MISMATCH"
            except ci.ARCHIVE_ERRORS:
                status, reason, role, complete = "INCOMPATIBLE", "CI_ARTIFACT_INVALID", "UNKNOWN", False
        receipt = _ci_receipt(source, intent, run_id, attempt, job, role, definition,
                              observed_at, status, reason, complete)
        receipt.update(attempt_history=history, evidence_class=role,
                       reference=digest([run_id, attempt, job["id"], details]))
        evidence["ci"][identifier] = receipt
        record["jobs"].append(dict(id=str(job["id"]), name=name, status=job["status"],
                                   conclusion=job.get("conclusion"), checkout=role,
                                   scope="COMPLETE" if complete else "PARTIAL",
                                   disposition=status, attempt=attempt, **details))
    return evidence, record


def _collect_owner(root, source, intent, as_of, selector):
    from assurance_owners import (local, package, retained, controller_terminal, require)
    from assurance_inputs import read_owned, parse_json
    from assurance_results import adapt
    if not OWNER_SELECTOR.fullmatch(selector) or _identity_status(source)[0] != "VERIFIED":
        raise ValueError("OWNER_SOURCE_MISMATCH")
    kind, key = selector.split(":", 1)
    commit, tree = source["candidate_commit"], source["candidate_tree"]
    result = {"receipts": {}}
    jobs = []

    def job(identifier, status, reference, original, complete):
        jobs.append(dict(id=reference[:24], name=identifier, status="observed",
                         conclusion=original, checkout="EXACT_CANDIDATE",
                         scope="COMPLETE" if complete else "PARTIAL", disposition=status))

    def typed(identifier, status, reference, original, when, cleanup, target):
        observed = _timestamp(when, as_of=as_of)
        require(observed and DIGEST.fullmatch(reference))
        return dict(schema_version=RECEIPT_SCHEMA, obligation_id=identifier,
                    candidate_commit=commit, candidate_tree=tree, profile=intent, target=target,
                    status=status, observed_at=observed.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    digest=reference, reference=reference, attempt=1, attempt_history=[],
                    complete=status == "VERIFIED", cleanup=cleanup, original_outcome=original,
                    terminal="OBSERVED", fixture=False, evidence_class="EXACT_CANDIDATE")

    if kind in ("lanes", "isolated"):
        single = None
        if kind == "isolated":
            raw = read_owned(root, kind, key)
            single = parse_json(raw)["lane_run"]
            require(re.fullmatch("[a-f0-9]{24}", single))
        groups, incomplete = local(root, source, as_of, single=single)
        for lane in sorted(set(groups) | incomplete):
            identifier = "lane:" + lane
            attempts = sorted(groups[lane], key=lambda r: (r["result"]["ended"], r["identity"]))
            if single:
                require(lane == "isolated" and len(attempts) == 1)
                from assurance_receipts import opened, load
                with opened(root, commit, single) as (fd, _):
                    require(load(fd, "manifest") == {"key": key})
            if lane in incomplete or len(attempts) > 32:
                result.setdefault("_lane_errors", {})[identifier] = "OWNER_SCOPE_INCOMPLETE"
                job(identifier, "PARTIAL", digest([commit, lane]), "INCOMPLETE", False)
                continue
            receipt = _project_lane(attempts[-1], intent)
            receipt["attempt"] = len(attempts)
            receipt["attempt_history"] = [_normal_status(a["status"]) for a in attempts[:-1]]
            if any(a["result"]["ended"] >= attempts[-1]["start"]["started"] and
                   a["status"] != attempts[-1]["status"] for a in attempts[:-1]):
                receipt.update(status="INCOMPATIBLE", complete=False, absent_fields=["OWNER_CONFLICT"])
            result["receipts"][identifier] = receipt
            job(identifier, receipt["status"], receipt["reference"], receipt["original_outcome"], receipt["complete"])
    elif kind == "package":
        pair = package(root, source)
        artifact = typed("artifact:source-package", "VERIFIED", pair["reference"], "VERIFIED",
                         pair["observed"], "ORIGINAL_OWNER", "release")
        artifact.update(type="source-tar", source_commit=commit, source_tree=tree, size=pair["size"],
                        digest=pair["archive"], evidence_class="ARTIFACT_BOUND")
        result["artifact"] = artifact
        job(artifact["obligation_id"], "VERIFIED", pair["archive"], "VERIFIED", True)
        sbom = pair["sbom"]
        status = {"validated": "VERIFIED", "failed": "FAILED", "skipped": "PARTIAL"}[sbom]
        proof = typed("artifact:sbom", status, pair["reference"], sbom.upper(), pair["observed"],
                      "ORIGINAL_OWNER", "release")
        if sbom == "validated":
            require(DIGEST.fullmatch(pair["sbom_digest"]))
            proof.update(digest=pair["sbom_digest"], evidence_class="ARTIFACT_BOUND")
        result["requirements"] = {"artifact:sbom": proof}
        job("artifact:sbom", status, pair["reference"], sbom.upper(), status == "VERIFIED")
    elif kind == "controller":
        raw = read_owned(root, kind, key)
        doc = parse_json(raw)
        report = adapt(root, kind, key, raw)
        meta = report["meta"]
        require((meta["commit"], meta["tree"]) == (commit, tree))
        controller_terminal(root, source, doc)
        complete = (meta["completeness"] == "OBSERVED_SCOPE" and meta["original"] == "PASS"
                    and report["cases"] and all(c["last"] == "PASS" for c in report["cases"].values()))
        status = "VERIFIED" if complete else ("FAILED" if meta["original"] == "FAIL" else "PARTIAL")
        proof = typed("lane:controller", status, digest(raw), meta["original"], doc["updated_at"],
                      doc["cleanup"]["status"], "devpc")
        result["receipts"]["lane:controller"] = proof
        job("lane:controller", status, digest(raw), meta["original"], bool(complete))
    else:
        # M08–09 explicitly declare qualified=false. Preserve observations without
        # promoting a physical fixture, a single interaction or a worker result.
        identifier, reference, original, cleanup, when = retained(root, source, selector)
        status = "FAILED" if original in ("FAIL", "FAILED") else "PARTIAL"
        proof = typed(identifier, status, reference, original, when, cleanup or "UNKNOWN",
                      "release" if kind == "security" else "native")
        proof.update(reason_code="OWNER_SCOPE_INCOMPLETE", evidence_class="UNKNOWN")
        result["security" if kind == "security" else "requirements"] = {identifier: proof}
        job(identifier, status, reference, original, False)
    require(jobs)
    return result, dict(kind="owner-report", owner=kind, repository="local-fixed-owner-root",
                        reference=digest(jobs), observed_at=as_of, authenticated=False,
                        candidate_commit=commit, candidate_tree=tree, base_commit=None,
                        workflow=None, workflow_path=None, event="local-owner", head_branch=None,
                        pull_request=None, scope="Single-owner Dev/Test only", jobs=jobs)


def _join(evidence, incoming):
    for group in ("receipts", "security", "requirements", "_lane_errors"):
        if not incoming.get(group):
            continue
        target = evidence.setdefault(group, {})
        for identifier, row in incoming[group].items():
            old = target.get(identifier)
            if group != "_lane_errors" and old and old != row:
                if (old["reference"] == row["reference"] and old["digest"] == row["digest"]
                        and old["status"] == row["status"]):
                    # A single-run selector can also be present in lanes:current.
                    # Keep the longer corroborated history for that same attempt.
                    if old["attempt"] != row["attempt"] and min(old["attempt"], row["attempt"]) == 1:
                        target[identifier] = max((old, row), key=lambda item: item["attempt"])
                        continue
                if old["status"] != row["status"] or old["reference"] == row["reference"]:
                    target[identifier] = dict(old, status="INCOMPATIBLE", complete=False,
                                              absent_fields=["OWNER_CONFLICT"])
                    continue
                # Retain both source references in collection. Prefer authenticated proof.
                if old.get("hosted") or old["observed_at"] >= row["observed_at"]:
                    continue
            target[identifier] = row
    if "artifact" in incoming:
        evidence["artifact"] = incoming["artifact"]


def collect_evidence(root=ROOT, base="HEAD~1", candidate="HEAD", intent="development", *,
                     as_of=None, ci_run=None, owner=None, now=None):
    """Collect only explicitly selected, fixed-owner evidence sources."""
    assessed_at = parse_as_of(as_of, now=now)
    source = workspace(root, candidate, base)
    collection = _empty_collection()
    evidence = {}
    selectors = []
    if ci_run:
        selectors.append("ci-run:" + str(ci_run))
        collection["network"] = "GH_API_READ_ONLY"
        collection["mode"] = "AUTHENTICATED_CI"
        plan, plan_error = _plan(root, base, candidate, intent)
        expected_jobs = sorted(set(plan.get("ci_obligations", []))) or list(JOBS)
        try:
            ci_evidence, source_record = _collect_ci(
                root, base, source, intent, assessed_at, str(ci_run), expected_jobs)
            evidence.update(ci_evidence)
            evidence.setdefault("_ci_errors", {}).update(ci_evidence.get("_ci_errors", {}))
            collection["sources"].append(source_record)
            for item in source_record["jobs"]:
                if item["disposition"] != "VERIFIED":
                    _add_collection_error(collection, "CI_CHECKOUT_MISMATCH" if item["checkout"] == "PR_INTEGRATION"
                                          else ci_evidence["ci"].get("ci:" + item["name"], {}).get("reason_code", "CI_JOB_MISSING"))
        except READ_ERRORS as exc:
            code = str(exc) if str(exc) in REASONS else "CI_LOOKUP_UNAVAILABLE"
            _add_collection_error(collection, code if code in REASONS else "CI_LOOKUP_UNAVAILABLE")
            evidence["_ci_errors"] = {"ci:" + job: code for job in expected_jobs}
            if plan_error:
                _add_collection_error(collection, "PLAN_UNAVAILABLE")
    owners = [owner] if isinstance(owner, str) else owner or []
    if len(owners) > 6 or len(set(owners)) != len(owners) or not all(
            OWNER_SELECTOR.fullmatch(x) for x in owners):
        raise ValueError("OWNER_SELECTOR_INVALID")
    for owner in sorted(owners):
        selectors.append("owner:" + owner)
        if ci_run:
            collection["mode"] = "MIXED"
        else:
            collection["mode"] = "OWNER_REPORT"
        try:
            owner_evidence, source_record = _collect_owner(root, source, intent, assessed_at, owner)
            _join(evidence, owner_evidence)
            collection["sources"].append(source_record)
        except READ_ERRORS as exc:
            _add_collection_error(collection, str(exc) if str(exc) in REASONS else "OWNER_REPORT_UNAVAILABLE")
    collection["selectors"] = selectors
    collection["errors"] = sorted(set(collection["errors"]))
    return evidence, collection


def _artifact_identity(evidence, source, intent, as_of):
    artifact = evidence.get("artifact") if isinstance(evidence, dict) else None
    default = {
        "status": "MISSING", "type": None, "digest": None, "source_commit": None,
        "source_tree": None, "profile": intent, "relationship": "UNAVAILABLE",
    }
    if artifact is None:
        return default, _empty_evidence("MISSING", reason="ARTIFACT_DIGEST_MISSING")
    if not isinstance(artifact, dict):
        return {**default, "status": "INCOMPATIBLE", "relationship": "INVALID"}, _empty_evidence(
            "INCOMPATIBLE", reason="ARTIFACT_BINDING_INVALID", kind="artifact")
    candidate = artifact.get("source_commit")
    tree = artifact.get("source_tree")
    value = artifact.get("digest")
    observed = _timestamp(artifact.get("observed_at"), as_of=as_of)
    if (not SHA.fullmatch(str(candidate)) or not SHA.fullmatch(str(tree))
            or candidate != source.get("candidate_commit") or tree != source.get("candidate_tree")
            or not DIGEST.fullmatch(str(value)) or observed is None
            or artifact.get("profile") != intent):
        return {**default, "status": "INCOMPATIBLE", "type": artifact.get("type"),
                "relationship": "INVALID"}, _empty_evidence(
                    "INCOMPATIBLE", reason="ARTIFACT_BINDING_INVALID", kind="artifact")
    ref = artifact.get("reference")
    if ref is not None and not DIGEST.fullmatch(str(ref)):
        return {**default, "status": "INCOMPATIBLE", "relationship": "INVALID"}, _empty_evidence(
            "INCOMPATIBLE", reason="ARTIFACT_BINDING_INVALID", kind="artifact")
    ref = ref or digest(artifact)
    result = {"status": "VERIFIED", "type": str(artifact.get("type", "artifact"))[:96],
              "digest": value, "source_commit": candidate, "source_tree": tree,
              "profile": intent, "relationship": "EXACT_SOURCE_BINDING"}
    proof = _evidence_from_receipt(artifact, source, intent, as_of, kind="artifact", reference=ref)
    if proof["status"] != "VERIFIED":
        result.update(status="INCOMPATIBLE", relationship="INVALID")
    if "size" in artifact:
        result["size"] = artifact["size"]
    return result, proof


def _normal_status(value):
    if value in ("PASS", "PASSED", "VERIFIED", "COMPLETE", "SUCCESS", "success"):
        return "VERIFIED"
    if value in ("FAIL", "FAILED", "FAILURE", "failure", "TIMED_OUT", "STARTUP_FAILURE"):
        return "FAILED"
    if value in ("startup_failure", "timed_out"):
        return "FAILED"
    if value in ("cancelled", "CANCELLED", "skipped", "neutral", "action_required", "stale"):
        return "STALE" if value == "stale" else "PARTIAL"
    if value in STATUSES:
        return value
    if value in ("SKIPPED", "NOT_RUN"):
        return "NOT_ASSESSED"
    return "UNKNOWN"


def _evidence_from_receipt(receipt, source, profile, as_of, *, kind="receipt",
                           fallback_status=None, reference=None):
    if not isinstance(receipt, dict):
        return _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_MALFORMED", kind=kind)
    fixture = receipt.get("fixture") is True
    kind = "fixture" if fixture else kind
    candidate = receipt.get("candidate_commit", receipt.get("source_commit"))
    tree = receipt.get("candidate_tree", receipt.get("source_tree"))
    observed = _timestamp(receipt.get("observed_at"), as_of=as_of)
    status = _normal_status(receipt.get("status", fallback_status))
    if receipt.get("schema_version") != RECEIPT_SCHEMA:
        return _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_SCHEMA_INCOMPATIBLE", kind=kind)
    if not fixture:
        required = ("status", "profile", "target", "observed_at", "attempt", "attempt_history",
                    "complete", "digest", "reference")
        missing = [field for field in required if field not in receipt or receipt[field] is None]
        if ("candidate_commit" not in receipt and "source_commit" not in receipt):
            missing.append("candidate_commit")
        if ("candidate_tree" not in receipt and "source_tree" not in receipt):
            missing.append("candidate_tree")
        if missing:
            return _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_FIELD_MISSING",
                                   kind=kind, absent_fields=missing)
    expires = receipt.get("expires_at", receipt.get("valid_until"))
    expired = False
    if expires is not None:
        try:
            expiry = datetime.fromisoformat(str(expires).removesuffix("Z") + "+00:00")
            expired = expiry <= datetime.fromisoformat(as_of[:-1] + "+00:00")
        except ValueError:
            return _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_EXPIRY_INVALID", kind=kind)
    history = receipt.get("attempt_history", [])
    if not isinstance(history, list) or len(history) > 32:
        return _empty_evidence("INCOMPATIBLE", reason="CI_ATTEMPT_INCOMPLETE", kind=kind)
    normalized_history = [_normal_status(item) for item in history]
    attempt = receipt.get("attempt", 1)
    valid = (
        SHA.fullmatch(str(candidate or "")) and SHA.fullmatch(str(tree or ""))
        and candidate == source.get("candidate_commit") and tree == source.get("candidate_tree")
        and receipt.get("profile") == profile and observed is not None
        and type(attempt) is int and 1 <= attempt <= 32
        and all(item in STATUSES for item in normalized_history)
    )
    if not valid:
        return _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_BINDING_INVALID", kind=kind)
    if attempt > 1 and (not normalized_history or (not fixture and len(history) != attempt - 1)):
        return _empty_evidence("INCOMPATIBLE", reason="CI_ATTEMPT_INCOMPLETE", kind=kind)
    if expired or receipt.get("freshness") == "STALE":
        status = "STALE"
    complete = receipt.get("complete") is True
    if not complete and status == "VERIFIED":
        status = "PARTIAL"
    value = receipt.get("digest")
    if value is not None and not DIGEST.fullmatch(str(value)):
        return _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_DIGEST_INVALID", kind=kind)
    ref = reference or receipt.get("reference") or value or (digest(receipt) if fixture else None)
    if not DIGEST.fullmatch(str(ref)):
        return _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_REFERENCE_INVALID", kind=kind)
    original_value = receipt.get("original_outcome", status)
    original = ("FAILED" if status == "VERIFIED" and any(item == "FAILED" for item in normalized_history)
                else _normal_status(original_value))
    if original == "UNKNOWN" and isinstance(original_value, str):
        original = original_value[:64]
    return {
        **{k: receipt[k] for k in ("evidence_class", "counts", "producer_attempt", "hosted") if k in receipt},
        "status": status, "kind": kind, "reference": ref, "digest": value or ref,
        "candidate_commit": candidate, "candidate_tree": tree,
        "profile": profile, "target": str(receipt.get("target", "unknown"))[:96],
        "observed_at": receipt.get("observed_at"), "freshness": "STALE" if status == "STALE" else "CURRENT",
        "compatibility": "COMPATIBLE" if status != "INCOMPATIBLE" else "INCOMPATIBLE",
        "completeness": "COMPLETE" if complete else "PARTIAL",
        "original_outcome": original, "attempt": attempt,
        "attempt_history": normalized_history, "absent_fields": list(receipt.get("absent_fields", []))[:16],
        "terminal": str(receipt.get("terminal", "NOT_OBSERVED"))[:64],
        "cleanup": str(receipt.get("cleanup", "NOT_OBSERVED"))[:64],
    }


def fixture_receipt(source, obligation_id, *, profile="qualification", status="VERIFIED",
                    target="fixture", observed_at="2026-12-30T00:00:00Z", attempt=1,
                    attempt_history=(), **extra):
    """Build a clearly synthetic receipt for deterministic contract tests only."""
    if not SHA.fullmatch(str(source.get("candidate_commit", ""))) or not SHA.fullmatch(
            str(source.get("candidate_tree", ""))):
        raise ValueError("FIXTURE_SOURCE_INVALID")
    value = {"schema_version": RECEIPT_SCHEMA, "obligation_id": obligation_id,
             "candidate_commit": source["candidate_commit"], "candidate_tree": source["candidate_tree"],
             "profile": profile, "target": target, "status": status,
             "observed_at": observed_at, "attempt": attempt,
             "attempt_history": list(attempt_history), "complete": True,
             "kind": "fixture", "fixture": True, "evidence_class": "FIXTURE", **extra}
    value["reference"] = digest(value)
    return value


def _receipt_for(evidence, identifier, *, group="receipts"):
    if not isinstance(evidence, dict):
        return None
    values = evidence.get(group, {})
    row = values.get(identifier) if isinstance(values, dict) else None
    if row is not None and (not isinstance(row, dict) or row.get("obligation_id") != identifier):
        return {"status": "INCOMPATIBLE"}
    return row


def _apply_receipt(receipt, source, intent, as_of, *, kind="receipt", reason_code="LANE_EVIDENCE_MISSING",
                   expected_target=None):
    if receipt is None:
        return _normal_status("NOT_ASSESSED"), _empty_evidence("NOT_ASSESSED", reason=reason_code, kind=kind), reason_code
    if (expected_target and receipt.get("fixture") is not True
            and receipt.get("target") != expected_target):
        return "INCOMPATIBLE", _empty_evidence("INCOMPATIBLE", reason="EVIDENCE_TARGET_MISMATCH", kind=kind), "EVIDENCE_TARGET_MISMATCH"
    evidence = _evidence_from_receipt(receipt, source, intent, as_of, kind=kind)
    if evidence["status"] == "INCOMPATIBLE":
        absent = evidence.get("absent_fields") or []
        reason = ("EVIDENCE_FIELD_MISSING" if any(item in {
            "status", "profile", "target", "observed_at", "attempt", "attempt_history",
            "complete", "digest", "reference", "candidate_commit", "candidate_tree"
        } for item in absent) else (absent or ["EVIDENCE_BINDING_INVALID"])[0])
        return "INCOMPATIBLE", evidence, reason
    status = evidence["status"]
    reason = receipt.get("reason_code") if isinstance(receipt.get("reason_code"), str) else None
    if reason not in REASONS:
        reason = {
        "VERIFIED": "EVIDENCE_VERIFIED",
        "FAILED": "EVIDENCE_FAILED",
        "PARTIAL": "EVIDENCE_INCOMPLETE",
        "STALE": "EVIDENCE_STALE",
        "REVIEW_NEEDED": "EVIDENCE_REVIEW_REQUIRED",
        }.get(status, reason_code)
    return status, evidence, reason


def _lane_obligation(row, intent, source, as_of, evidence):
    identifier = "lane:" + row["id"]
    mandatory = intent != "development" and bool(row.get("required"))
    owner_action = "authority" in row.get("prerequisites", ()) or row.get("scope") in ("physical", "runtime")
    receipt = _receipt_for(evidence, identifier)
    if identifier in evidence.get("_lane_errors", {}):
        status, reason_code = "PARTIAL", evidence["_lane_errors"][identifier]
        proof = _empty_evidence(status, reason=reason_code)
    elif receipt is not None:
        status, proof, reason_code = _apply_receipt(receipt, source, intent, as_of,
                                                    reason_code="LANE_EVIDENCE_MISSING",
                                                    expected_target="native" if row.get("scope") == "physical" else "devpc")
    elif not row.get("owner"):
        status, proof, reason_code = "BLOCKED", _empty_evidence("BLOCKED", reason="LANE_ROUTE_UNREGISTERED"), "LANE_ROUTE_UNREGISTERED"
    elif owner_action and intent != "development":
        status, proof, reason_code = "DEFERRED", _empty_evidence("DEFERRED", reason="LANE_OWNER_DEFERRED"), "LANE_OWNER_DEFERRED"
    elif mandatory:
        status, proof, reason_code = "MISSING", _empty_evidence("MISSING", reason="LANE_EVIDENCE_MISSING"), "LANE_EVIDENCE_MISSING"
    else:
        status, proof, reason_code = "NOT_ASSESSED", _empty_evidence("NOT_ASSESSED", reason="LANE_EVIDENCE_MISSING"), "LANE_EVIDENCE_MISSING"
    return _obligation(
        identifier, status=status, applicable=True, mandatory=mandatory,
        origin="assurance catalog and change-impact plan", owner=row.get("owner") or row["route"],
        scope=row.get("scope", "unknown"), reason_code=reason_code,
        next_action=_next("Run or review the owning lane receipt for this exact candidate.", row.get("route"),
                          owner_action=owner_action, permission=owner_action,
                          prerequisites=row.get("prerequisites", ())),
        evidence=proof, profile=intent, target="native" if row.get("scope") == "physical" else "devpc",
        cleanup=_cleanup(row.get("producer") or row.get("owner"), terminal=proof["terminal"], disposition=proof["cleanup"]),
    )


def _ci_obligation(job, intent, source, as_of, evidence):
    identifier = "ci:" + job
    mandatory = intent in ("qualification", "release")
    receipt = _receipt_for(evidence, identifier, group="ci")
    if receipt is not None:
        status, proof, reason_code = _apply_receipt(receipt, source, intent, as_of, kind="ci",
                                                    reason_code="CI_RECEIPT_UNAVAILABLE", expected_target="hosted")
        if proof["status"] == "FAILED":
            reason_code = "CI_ATTEMPT_FAILED"
        elif proof["attempt"] and proof["attempt"] > 1 and not proof["attempt_history"]:
            status, reason_code = "INCOMPATIBLE", "CI_ATTEMPT_INCOMPLETE"
    elif mandatory:
        reason_code = (evidence.get("_ci_errors", {}).get(identifier)
                       if isinstance(evidence.get("_ci_errors"), dict) else None)
        if reason_code not in REASONS:
            reason_code = "CI_RECEIPT_UNAVAILABLE"
        status = "ENVIRONMENT_PARTIAL" if reason_code == "CI_LOOKUP_UNAVAILABLE" else "MISSING"
        proof = _empty_evidence(status, reason=reason_code, kind="ci")
    else:
        status, proof, reason_code = "NOT_ASSESSED", _empty_evidence("NOT_ASSESSED", reason="CI_RECEIPT_UNAVAILABLE", kind="ci"), "CI_RECEIPT_UNAVAILABLE"
    return _obligation(
        identifier, status=status, applicable=True, mandatory=mandatory,
        origin=CI, owner="GitHub Actions", scope="hosted exact checkout", reason_code=reason_code,
        next_action=_next("Inspect the required hosted job on the exact candidate checkout.", None,
                          owner_action=True, permission=False, prerequisites=("authenticated CI receipt",)),
        evidence=proof, profile=intent, target="hosted", cleanup=_cleanup("GitHub Actions", terminal=proof["terminal"], disposition=proof["cleanup"]),
    )


def _requirement_obligation(req, intent, source, as_of, evidence):
    identifier = req["id"]
    mandatory = intent in req["mandatory"]
    group = "security" if req["kind"] == "security" else "requirements"
    receipt = _receipt_for(evidence, identifier, group=group)
    if receipt is not None:
        status, proof, reason_code = _apply_receipt(receipt, source, intent, as_of,
                                                    kind="receipt" if req["kind"] != "artifact" else "artifact",
                                                    reason_code="RELEASE_ARTIFACT_MISSING" if req["kind"] == "artifact" else "SECURITY_RECEIPT_UNAVAILABLE",
                                                    expected_target="native" if req["kind"] == "native" else "release")
        if req["kind"] == "security" and status == "VERIFIED" and receipt.get("coverage_complete") is not True:
            status, reason_code = "PARTIAL", "SECURITY_COVERAGE_INCOMPLETE"
            proof = {**proof, "status": status, "completeness": "PARTIAL",
                     "absent_fields": sorted(set(proof.get("absent_fields", [])
                                                  + [reason_code]))[:16]}
        if receipt.get("review_only") is True or receipt.get("exception") in ("PROPOSED", "EXPIRED", "MISMATCHED"):
            status, reason_code = "REVIEW_NEEDED", "SECURITY_REVIEW_ONLY"
    elif req["owner_only"] and intent in ("qualification", "release"):
        status, proof, reason_code = "DEFERRED", _empty_evidence("DEFERRED", reason="OWNER_ONLY_DEFERRED"), "OWNER_ONLY_DEFERRED"
    elif mandatory:
        code = "OWNER_APPROVAL_MISSING" if req["kind"] == "approval" else (
            "SECURITY_RECEIPT_UNAVAILABLE" if req["kind"] == "security" else "RELEASE_ARTIFACT_MISSING")
        status, proof, reason_code = "MISSING", _empty_evidence("MISSING", reason=code, kind="artifact" if req["kind"] == "artifact" else "none"), code
    else:
        code = "SECURITY_RECEIPT_UNAVAILABLE" if req["kind"] == "security" else "RELEASE_ARTIFACT_MISSING"
        status, proof, reason_code = "NOT_ASSESSED", _empty_evidence("NOT_ASSESSED", reason=code, kind="artifact" if req["kind"] == "artifact" else "none"), code
    action_text = "Obtain the supported release evidence from its independent owner."
    if req["kind"] == "approval":
        action_text = "Request independent Owner review; M10 cannot create or infer approval."
    elif req["owner_only"]:
        action_text = "Coordinate the separately authorized Owner or physical/runtime qualification."
    return _obligation(
        identifier, status=status, applicable=True, mandatory=mandatory,
        origin=req["origin"], owner=req["owner"], scope=req["scope"], reason_code=reason_code,
        next_action=_next(action_text, req["route"], owner_action=True, permission=req["owner_only"],
                          prerequisites=("independent owner evidence",)),
        evidence=proof, profile=intent,
        target="native" if req["kind"] == "native" else "release",
        cleanup=_cleanup(req["owner"], terminal=proof["terminal"], disposition=proof["cleanup"]),
    )


def _storage_obligation(root, intent):
    observed = capacity(root, "qualification-controller")
    if observed.get("accounting") != "CURRENT":
        status, code = "PARTIAL", "STORAGE_ACCOUNTING_INCOMPLETE"
    else:
        status, code = "NOT_ASSESSED", "STORAGE_OBSERVATION_ONLY"
    return _obligation(
        "storage:admission", status=status, applicable=True, mandatory=False,
        origin="existing Development Storage Framework", owner="storage admission owner",
        scope="current Dev-PC observation", reason_code=code,
        next_action=_next("Review the existing storage owner observation before any separately authorized producer.",
                          "lite:dev:storage:p5:regression", owner_action=True),
        evidence={**_empty_evidence(status, reason=code, kind="observation"),
                  "target": "devpc", "completeness": "PARTIAL" if status == "PARTIAL" else "UNKNOWN"},
        profile=intent, target="devpc", cleanup=_cleanup("storage admission owner"),
    )


def _plan(root, base, candidate, intent):
    try:
        return build_plan(root, base, candidate, intent), None
    except READ_ERRORS as exc:
        return {"schema_version": "assurance-plan/v1", "source": workspace(root, candidate, base),
                "inputs": {}, "lanes": [], "ci_obligations": [], "uncertainties": ["PLAN_UNAVAILABLE"],
                "fallback": True, "plan_id": None}, str(type(exc).__name__)


def _source_obligation(source, intent):
    status, code = _identity_status(source)
    return _obligation(
        "source:candidate-identity", status=status, applicable=True, mandatory=True,
        origin="assurance_source.workspace", owner="developer", scope="exact committed checkout",
        reason_code=code,
        next_action=_next("Use a clean checkout with exact base and candidate refs.", None),
        evidence={**_empty_evidence(status, reason=code, kind="observation"),
                  "candidate_commit": source.get("candidate_commit"), "candidate_tree": source.get("candidate_tree"),
                  "profile": intent, "target": "devpc", "freshness": "CURRENT" if status == "VERIFIED" else "UNKNOWN",
                  "compatibility": "COMPATIBLE" if status == "VERIFIED" else "UNKNOWN",
                  "completeness": "COMPLETE" if status == "VERIFIED" else "PARTIAL"},
        profile=intent, target="devpc", cleanup=_cleanup("developer", terminal="NOT_APPLICABLE", disposition="NOT_APPLICABLE"),
    )


def _decision(obligations, source_status, plan_error, intent):
    applicable = [row for row in obligations if row["applicable"]]
    mandatory = [row for row in applicable if row["mandatory"]]
    if plan_error or source_status == "UNKNOWN":
        decision = "UNKNOWN"
    elif any(row["status"] == "FAILED" for row in mandatory):
        decision = "NOT READY — FAILED"
    elif source_status != "VERIFIED" or any(row["status"] != "VERIFIED" for row in mandatory):
        decision = "NOT READY — INCOMPLETE/BLOCKED"
    else:
        decision = "READY FOR SCOPED OWNER REVIEW"
    counts = Counter(row["status"] for row in applicable)
    return decision, {
        "decision": decision,
        "evidence_status": "COMPLETE" if mandatory and all(row["status"] == "VERIFIED" for row in mandatory) else "PARTIAL",
        "scope": "source-only Dev/Test review" if intent == "development" else "Dev-PC qualification or release review",
        "mandatory_total": len(mandatory),
        "mandatory_verified": sum(row["status"] == "VERIFIED" for row in mandatory),
        "applicable_total": len(applicable),
        "status_counts": dict(sorted(counts.items())),
    }


def _blockers(obligations):
    return [
        {"id": row["id"], "status": row["status"], "mandatory": row["mandatory"],
         "reason_code": row["reason_code"], "reason": row["reason"], "owner": row["owner"],
         "scope": row["scope"], "next_action": row["next_action"]}
        for row in sorted(obligations, key=lambda item: (not item["mandatory"], item["id"]))
        if row["mandatory"] and row["status"] != "VERIFIED"
    ][:MAX_CHECKLIST]


def _checklist(obligations):
    rows = []
    for index, row in enumerate(sorted(
            (item for item in obligations if item["status"] != "VERIFIED" and item["applicable"]),
            key=lambda item: (not item["mandatory"], item["id"])), 1):
        action = row["next_action"]
        rows.append({"order": index, "obligation_id": row["id"], "priority": "REQUIRED" if row["mandatory"] else "CONTEXT",
                     "status": row["status"], "action": action["text"], "route": action["route"],
                     "owner_action": action["owner_action"], "permission_required": action["permission_required"],
                     "prerequisites": action["prerequisites"]})
    return rows[:MAX_CHECKLIST]


def assess(root=ROOT, base="HEAD~1", candidate="HEAD", intent="development", *, as_of=None,
           evidence=None, now=None, command="readiness", collection=None):
    if intent not in INTENTS or command not in COMMANDS:
        raise ValueError("READINESS_SELECTOR_INVALID")
    evidence = evidence or {}
    if not isinstance(evidence, dict):
        raise ValueError("READINESS_EVIDENCE_INVALID")
    assessed_at = parse_as_of(as_of, now=now)
    source = workspace(root, candidate, base)
    plan, plan_error = _plan(root, base, candidate, intent)
    collection = deepcopy(collection) if isinstance(collection, dict) else _empty_collection()
    obligations = [_source_obligation(source, intent)]
    scopes = {item.id: item.scope for item in LANES}
    for row in plan.get("lanes", []):
        if row.get("disposition") != "not-applicable":
            row = {**row, "scope": scopes.get(row["id"], row.get("scope", "unknown"))}
            obligations.append(_lane_obligation(row, intent, source, assessed_at, evidence))
    for job in sorted(set(plan.get("ci_obligations", []))):
        obligations.append(_ci_obligation(job, intent, source, assessed_at, evidence))
        receipt = evidence.get("ci", {}).get("ci:" + job, {})
        if receipt.get("evidence_class") == "PR_INTEGRATION" and receipt.get("complete") is True:
            integration = dict(receipt, status="VERIFIED", absent_fields=[], reason_code="PR_INTEGRATION_VERIFIED")
            proof = _evidence_from_receipt(integration, source, intent, assessed_at, kind="ci")
            obligations.append(_obligation("integration:" + job, status=proof["status"],
                applicable=True, mandatory=False, origin=CI, owner="GitHub Actions", target="hosted",
                profile=intent, scope="PR_INTEGRATION", reason_code="PR_INTEGRATION_VERIFIED",
                next_action=_next("Review the separate exact candidate obligation."), evidence=proof))
    artifact, artifact_proof = _artifact_identity(evidence, source, intent, assessed_at)
    for req in RELEASE_REQUIREMENTS:
        row = _requirement_obligation(req, intent, source, assessed_at, evidence)
        if req["id"] == "artifact:source-package" and evidence.get("artifact") is not None:
            row["evidence"] = artifact_proof
            row["status"] = artifact_proof["status"]
            row["reason_code"] = ("EVIDENCE_VERIFIED" if artifact_proof["status"] == "VERIFIED"
                                   else artifact_proof["absent_fields"][0]
                                   if artifact_proof.get("absent_fields") else "ARTIFACT_BINDING_INVALID")
            row["reason"] = (_reason(row["reason_code"])
                              if row["reason_code"] != "EVIDENCE_VERIFIED"
                              else "The supported artifact receipt is bound to the exact source candidate and tree.")
            row["cleanup"] = _cleanup(row["owner"], terminal=artifact_proof["terminal"],
                                      disposition=artifact_proof["cleanup"])
        obligations.append(row)
    obligations.append(_storage_obligation(root, intent))
    obligations = sorted(obligations, key=lambda row: row["id"])
    source_status = next(row["status"] for row in obligations if row["id"] == "source:candidate-identity")
    decision, aggregate = _decision(obligations, source_status, plan_error, intent)
    blockers = _blockers(obligations)
    checklist = _checklist(obligations)
    fingerprints = _fingerprints(root, plan)
    identity = {
        "base_commit": source.get("base_commit"), "base_tree": source.get("base_tree"),
        "candidate_commit": source.get("candidate_commit"), "candidate_tree": source.get("candidate_tree"),
        "fingerprints": fingerprints, "artifact": artifact,
    }
    report = {
        "schema_version": SCHEMA_VERSION, "command": command, "execution_authorization": False,
        "assessed_at": assessed_at, "intent": intent,
        "scope": aggregate["scope"], "source": source, "identity": identity,
        "aggregate": aggregate, "obligations": obligations, "blockers": blockers,
        "checklist": checklist,
        "next_safe_action": (checklist[0]["action"] if checklist else
                             "Review this scoped advisory with the Owner; no release, signing, deployment or activation is authorized."),
        "history": {"state": "NOT_REQUESTED", "records": []},
        "comparison": None, "baseline": None,
        "collection": collection,
        "guidance": ("Source-only Dev/Test readiness is advisory. Review release, native, lifecycle and Owner gates separately."
                      if intent != "release" else
                      "Release-target review remains advisory and requires independent artifact, lifecycle, native and Owner evidence."),
        "plan_id": plan.get("plan_id"),
        "plan_uncertainties": sorted(set(plan.get("uncertainties", [])))[:64],
    }
    report["aggregate"]["status_counts"] = dict(sorted(Counter(row["status"] for row in report["obligations"]).items()))
    report["aggregate"]["decision"] = decision
    return report


def _report_id(report):
    value = deepcopy(report)
    value.pop("report_id", None)
    return digest(value)


def _with_report_id(report):
    value = deepcopy(report)
    value["report_id"] = _report_id(value)
    return value


def export_report(report):
    """Write one new bounded convenience report; never overwrite an existing report."""
    value = _with_report_id(report)
    raw = canonical(value)
    if len(raw) > MAX_REPORT:
        raise ValueError("OUTPUT_LIMIT")
    EXPORT_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    if EXPORT_ROOT.is_symlink() or EXPORT_ROOT.stat().st_mode & 0o022:
        raise ValueError("EXPORT_ROOT_UNSAFE")
    path = EXPORT_ROOT / (value["report_id"] + ".json")
    if path.exists():
        if path.is_symlink() or path.stat().st_mode & 0o022 or path.read_bytes() != raw:
            raise ValueError("EXPORT_COLLISION")
        return value
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    return value


def _read_export(selector):
    if not DIGEST.fullmatch(str(selector)):
        raise ValueError("HISTORY_SELECTOR_INVALID")
    path = EXPORT_ROOT / (selector + ".json")
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError("HISTORY_NOT_FOUND")
    info = path.stat()
    if info.st_uid != os.geteuid() or info.st_mode & 0o077 or info.st_size <= 0 or info.st_size > MAX_REPORT:
        raise ValueError("HISTORY_CUSTODY_INVALID")
    value = decode(path.read_bytes())
    if value.get("schema_version") != SCHEMA_VERSION or value.get("report_id") != selector:
        raise ValueError("HISTORY_IDENTITY_INVALID")
    if _report_id(value) != selector:
        raise ValueError("HISTORY_DIGEST_INVALID")
    schema(ROOT, "readiness", value)
    return value


def compare_reports(current, baseline):
    """Compare two exported readiness reports without converting differences to approval."""
    reasons = []
    for field in ("intent", "scope"):
        if current.get(field) != baseline.get(field):
            reasons.append("profile_" + field + "_changed")
    for field in ("base_commit", "base_tree", "candidate_commit", "candidate_tree"):
        if current.get("identity", {}).get(field) != baseline.get("identity", {}).get(field):
            reasons.append("identity_" + field + "_changed")
    ca = current.get("identity", {}).get("artifact", {}).get("digest")
    ba = baseline.get("identity", {}).get("artifact", {}).get("digest")
    if ca and ba and ca != ba:
        reasons.append("identity_artifact_changed")
    for field in ("catalog", "policy", "schema", "ci", "impact"):
        if current.get("identity", {}).get("fingerprints", {}).get(field) != baseline.get("identity", {}).get("fingerprints", {}).get(field):
            reasons.append("fingerprint_" + field + "_changed")
    if reasons:
        return {"eligible": False, "disposition": "INCOMPARABLE", "reasons": sorted(set(reasons)), "changes": []}
    old = {row["id"]: row for row in baseline.get("obligations", [])}
    new = {row["id"]: row for row in current.get("obligations", [])}
    changes = []
    for identifier in sorted(set(old) | set(new)):
        before, after = old.get(identifier), new.get(identifier)
        if before is None or after is None:
            changes.append({"obligation_id": identifier, "disposition": "APPLICABILITY_CHANGED",
                            "before": before["status"] if before else "NOT_APPLICABLE",
                            "after": after["status"] if after else "NOT_APPLICABLE"})
            continue
        if before["applicable"] != after["applicable"]:
            disposition = "APPLICABILITY_CHANGED"
        elif before["status"] == after["status"] == "VERIFIED":
            continue
        elif before["status"] == after["status"] and not before["mandatory"]:
            continue
        elif before["status"] == "VERIFIED" and after["status"] != "VERIFIED":
            disposition = "NOW_STALE" if after["status"] == "STALE" else "NEWLY_BLOCKING"
        elif before["status"] != "VERIFIED" and after["status"] == "VERIFIED":
            disposition = "RESOLVED_WITH_EVIDENCE"
        else:
            disposition = "STILL_BLOCKING"
        changes.append({"obligation_id": identifier, "disposition": disposition,
                        "before": before["status"], "after": after["status"]})
    return {"eligible": True, "disposition": "COMPARABLE", "reasons": [], "changes": changes[:MAX_CHECKLIST]}


def comparison(root, args):
    if not args.run and not args.baseline_run:
        report = assess(root, args.base, args.candidate, args.intent, as_of=getattr(args, "as_of", None), command="readiness:compare")
        report["comparison"] = {"eligible": False, "disposition": "INCOMPARABLE", "reasons": ["NO_SUPPORTED_HISTORY"], "changes": []}
        report["guidance"] = "Export two reports with --export, then compare their digest-addressed IDs. No prior report is available here."
        return report
    try:
        current = _read_export(args.run)
        baseline = _read_export(args.baseline_run)
    except (FileNotFoundError, OSError, ValueError):
        report = assess(root, args.base, args.candidate, args.intent, as_of=getattr(args, "as_of", None), command="readiness:compare")
        report["comparison"] = {"eligible": False, "disposition": "INCOMPARABLE", "reasons": ["HISTORY_NOT_FOUND"], "changes": []}
        report["guidance"] = "The selected report IDs are not available as private bounded M10 exports."
        return report
    report = deepcopy(current)
    report["command"] = "readiness:compare"
    report.pop("report_id", None)
    report["baseline"] = {"report_id": baseline["report_id"], "candidate_commit": baseline["identity"].get("candidate_commit"),
                           "candidate_tree": baseline["identity"].get("candidate_tree")}
    report["comparison"] = compare_reports(current, baseline)
    report["guidance"] = "Comparison is advisory and preserves original attempts; it cannot waive a gate or grant execution authorization."
    return report


def render(view, report, details=False):
    view.field("Candidate", (report.get("identity", {}).get("candidate_commit") or "UNKNOWN") + " / " +
               (report.get("identity", {}).get("candidate_tree") or "UNKNOWN"), "info")
    view.field("Intent", report.get("intent", "UNKNOWN"), "info")
    aggregate = report.get("aggregate", {})
    decision = aggregate.get("decision", "UNKNOWN")
    tone = "ok" if decision.startswith("READY") else "danger" if "FAILED" in decision else "warn" if "INCOMPLETE" in decision else "muted"
    view.field("Decision", decision, tone)
    view.field("Execution authorization", str(report.get("execution_authorization", False)).lower(), "danger")
    view.line("Scope | " + str(report.get("scope", "UNKNOWN")))
    view.line("Evidence | " + str(aggregate.get("evidence_status", "UNKNOWN")) +
              " | required " + str(aggregate.get("mandatory_verified", 0)) + "/" + str(aggregate.get("mandatory_total", 0)))
    collection = report.get("collection") or {}
    view.line("Collection | " + str(collection.get("mode", "OFFLINE")) +
              " | network " + str(collection.get("network", "NOT_REQUESTED")))
    if collection.get("errors"):
        view.line("Collection errors | " + ", ".join(collection["errors"]), "warn")
    if details:
        for source in collection.get("sources", []):
            for job in source["jobs"]:
                view.line(f"  {job['name']} | {job['checkout']} | {job['conclusion']} | {job['disposition']}")
            view.line("Collection source | " + str(source.get("owner", "UNKNOWN")) +
                      " | " + str(source.get("reference", "UNKNOWN")) +
                      " | authenticated " + str(source.get("authenticated", False)).lower())
    if report.get("command") == "readiness:compare":
        comp = report.get("comparison") or {}
        view.field("Comparison", comp.get("disposition", "UNKNOWN"), "ok" if comp.get("eligible") else "warn")
        view.line("Reasons | " + ", ".join(comp.get("reasons", [])))
        for row in comp.get("changes", []):
            view.field(row["obligation_id"], row["disposition"])
        return
    view.line("Obligations")
    checklist_only = report.get("command") == "readiness:checklist"
    for row in report.get("obligations", []):
        if checklist_only and row["status"] == "VERIFIED":
            continue
        if not details and row["status"] == "VERIFIED":
            view.field(row["id"], row["status"], "ok")
            continue
        tone = "ok" if row["status"] == "VERIFIED" else "danger" if row["status"] in ("FAILED", "BLOCKED") else "warn" if row["status"] not in ("NOT_APPLICABLE", "UNKNOWN") else "muted"
        view.field(row["id"] + (" (required)" if row["mandatory"] else ""), row["status"], tone)
        view.line("  " + row["reason"] + " | owner " + row["owner"])
        if details or row["status"] != "VERIFIED":
            view.line("  Next | " + row["next_action"]["text"] +
                      (" | " + row["next_action"]["route"] if row["next_action"]["route"] else ""))
            evidence = row["evidence"]
            view.line("  Evidence | " + evidence["status"] + " / " + evidence["kind"] + " / " + evidence["compatibility"])
            if evidence.get("evidence_class"):
                view.line("  Scope | " + evidence["evidence_class"] + " | original " + str(evidence["original_outcome"]))
            if evidence.get("attempt_history"):
                view.line("  Prior attempts | " + " · ".join(evidence["attempt_history"]))
            if evidence.get("counts"):
                view.line("  Cases | " + " · ".join(f"{k} {v}" for k, v in evidence["counts"].items()))
    if report.get("checklist"):
        view.line("Next safe actions")
        for item in report["checklist"][:MAX_CHECKLIST]:
            view.line(f"{item['order']}. {item['action']}" + (f" | task {item['route']}" if item["route"] else ""), "warn")
    view.line(report.get("guidance", "Advisory only. No task dispatched or authorized."), "info")
