#!/usr/bin/env python3
"""Small shared, truthful terminal presentation for QTC and QL-I commands."""
from __future__ import annotations

import os
import re
import sys
from typing import Any, Iterable


_ANSI = {
    "blue": "\033[36m",
    "green": "\033[32m",
    "amber": "\033[33m",
    "red": "\033[31m",
    "muted": "\033[2m",
    "reset": "\033[0m",
}

_LABELS = {
    "AUTHORIZED": "READY",
    "VALID": "VERIFIED",
    "ELIGIBLE": "AUTHORIZED",
    "RECONCILED": "RECONCILED",
    "READY_FOR_QUALIFICATION": "READY",
    "INFRASTRUCTURE_READY": "READY",
    "ENROLLED": "ENROLLED",
    "BLOCKED": "BLOCKED",
    "INITIAL_TRUST_REQUIRED": "PENDING",
    "TRUSTED_INSTALLATION_REQUIRED": "PENDING",
    "HOST_PREPARATION_BLOCKED": "BLOCKED",
    "CANDIDATE_NOT_ELIGIBLE": "BLOCKED",
    "CONTAINMENT_UNPROVED": "BLOCKED",
    "OWNER_AUTHORIZATION_REQUIRED": "PENDING",
    "INDEPENDENT_REVIEW_REQUIRED": "PENDING",
    "ENROLLMENT_PREPARED": "PENDING",
    "ENROLLMENT_IN_PROGRESS": "PENDING",
    "ENROLLMENT_RECONCILIATION_REQUIRED": "PENDING",
    "REVIEW_PACKAGE_PREPARED": "PENDING",
    "OWNER_APPROVAL_PREPARED": "PENDING",
    "OS_PREREQUISITES_READY": "READY",
    "OS_PREREQUISITE_REQUIRED": "PENDING",
    "OS_PREREQUISITE_INSTALLATION_BLOCKED": "BLOCKED",
    "OS_PREREQUISITE_CUSTODY_INVALID": "BLOCKED",
    "OS_PREREQUISITE_STATUS_UNAVAILABLE": "BLOCKED",
    "OS_PREREQUISITE_ROOT_INVOCATION_FORBIDDEN": "BLOCKED",
    "stage-complete": "COMPLETE",
    "recovery-required": "PENDING",
    "incomplete": "PENDING",
    "TRUST_CUSTODY_INVALID": "BLOCKED",
    "ACTIVE_TRANSACTION_BLOCKED": "BLOCKED",
    "INDEPENDENT_SERVICE_UNAVAILABLE": "BLOCKED",
    "ENROLLMENT_BLOCKED": "BLOCKED",
    "QUALIFICATION_NOT_STARTED": "NOT STARTED",
}

_GUIDANCE = {
    "OS_PREREQUISITE_REQUIRED": (
        "A mandatory native prerequisite is missing; run the one-time bounded OS setup before Owner package preparation.",
        [{"description": "Install the fixed nftables prerequisite without starting qualification.",
          "command": "task lite:dev:qualification:setup:os -- --json",
          "effect": "bounded_os_maintenance", "authorization_required": True}],
        True, True, True,
    ),
    "OS_PREREQUISITE_NONINTERACTIVE_SUDO_REQUIRED": (
        "The fixed OS installer could not obtain noninteractive sudo authorization.",
        [{"description": "Have the OS Owner restore the bounded noninteractive apt authorization, then retry the one-time setup.",
          "command": "task lite:dev:qualification:setup:os -- --json",
          "effect": "bounded_os_maintenance", "authorization_required": True}],
        True, True, True,
    ),
    "QTC_INITIAL_TRUST_REQUIRED": (
        "Independent Owner-authorized enrollment is required before protected QTC state can be used.",
        [{"description": "Prepare the exact reviewable enrollment plan.",
          "command": "task lite:dev:qualification:qtc:enrollment:prepare",
          "effect": "read_write_developer_state", "authorization_required": False}],
        False, True, True,
    ),
    "QTC_POLICY_CUSTODY_INVALID": (
        "Protected policy custody is invalid; stop and preserve the diagnostic state.",
        [{"description": "Inspect read-only QTC status.",
          "command": "task lite:dev:qualification:qtc:status",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "QTC_QLI_POLICY_REQUIRED": (
        "The protected QL-I policy is unavailable; no QTC authority can be inferred from the checkout.",
        [{"description": "Inspect the read-only enrollment status.",
          "command": "task lite:dev:qualification:qtc:enrollment:status",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "QTC_TRUSTED_INSTALLATION_REQUIRED": (
        "The independently approved QTC bundle is not installed or cannot be verified.",
        [{"description": "Prepare the exact Owner-reviewable enrollment plan.",
          "command": "task lite:dev:qualification:qtc:enrollment:prepare",
          "effect": "read_write_developer_state", "authorization_required": False}],
        False, True, True,
    ),
    "QTC_OWNER_ADMINISTRATOR_REQUIRED": (
        "The fixed enrollment boundary requires the separately authorized Owner administrator.",
        [{"description": "After independent review and protected staging, execute the fixed no-argument enrollment wrapper.",
          "command": "sudo /opt/pocketlab-qualification/bootstrap/qli-enroll",
          "effect": "independently_authorized_enrollment", "authorization_required": True}],
        False, True, True,
    ),
    "QTC_TRUSTED_STAGING_REQUIRED": (
        "The exact reviewed bundle is not present under the protected staging root.",
        [{"description": "Have the Owner-controlled staging process install the reviewed plan, source and manifest.",
          "command": "Protected staging required before qli-enroll",
          "effect": "owner_controlled_staging", "authorization_required": True}],
        False, True, True,
    ),
    "QTC_ENROLLMENT_RECONCILIATION_REQUIRED": (
        "Enrollment stopped with durable state preserved; blind replay is unsafe.",
        [{"description": "Inspect the enrollment phases and preserve the protected transaction for Owner review.",
          "command": "task lite:dev:qualification:qtc:enrollment:status -- --json",
          "effect": "read_only", "authorization_required": False}],
        False, True, True,
    ),
    "QTC_CONTAINMENT_UNPROVED": (
        "Effective containment has not been independently observed for the requested run.",
        [{"description": "Request one fixed run-scoped containment observation after authorization.",
          "command": "task lite:dev:qualification:qtc:admin-request",
          "effect": "effectful_reconciliation", "authorization_required": True}],
        False, True, True,
    ),
    "QTC_CONTAINMENT_NAMESPACE_PATH_INVALID": (
        "The protected containment namespace path is not the approved fixed boundary.",
        [{"description": "Inspect status and preserve the protected configuration for Owner review.",
          "command": "task lite:dev:qualification:qtc:status -- --json",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "QLI_ADMINISTRATOR_POLICY_REQUIRED": (
        "The protected administrator policy is unavailable; routine setup remains blocked.",
        [{"description": "Prepare the exact reviewable enrollment plan.",
          "command": "task lite:dev:qualification:qtc:enrollment:prepare",
          "effect": "read_write_developer_state", "authorization_required": False}],
        False, True, True,
    ),
    "QTC_CANDIDATE_NOT_ELIGIBLE": (
        "The current source or protected eligibility record is not authorized.",
        [{"description": "Inspect the exact source and eligibility observation.",
          "command": "task lite:dev:qualification:qtc:status -- --json",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "QTC_CONTAINMENT_OBSERVATION_STALE": (
        "Current run-bound containment evidence is stale and cannot authorize execution.",
        [{"description": "Inspect infrastructure without starting qualification.",
          "command": "task lite:dev:qualification:qtc:status",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "QTC_INDEPENDENT_SERVICE_UNAVAILABLE": (
        "An independently controlled qualification service is unavailable.",
        [{"description": "Request only the fixed administrator reconciliation operation.",
          "command": "task lite:dev:qualification:qtc:admin-request",
          "effect": "effectful_reconciliation", "authorization_required": True}],
        True, True, True,
    ),
    "QTC_ACTIVE_TRANSACTION": (
        "An active or uncertain transaction is present; blind replay is unsafe.",
        [{"description": "Inspect status and preserve transaction evidence.",
          "command": "task lite:dev:qualification:qtc:status -- --json",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "OWNER_AUTHORIZATION_REQUIRED": (
        "The review package is prepared, but independent Owner authorization and protected staging are still required.",
        [{"description": "Review the generated package and use the fixed review-only helper; do not execute enrollment.",
          "command": "task lite:dev:qualification:qtc:enrollment:review-package -- --output <unprivileged-review-directory>",
          "effect": "read_write_developer_state", "authorization_required": False}],
        False, True, True,
    ),
    "QLI_STAGE_LIMIT_ENFORCED": (
        "The selected QL-V stage completed its bounded source path; full qualification was not started.",
        [{"description": "Inspect the stage-limited readback before any separately authorized next stage.",
          "command": "task lite:dev:storage:p5:r01:live:status -- --json",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "QLI_STAGE_RUN_REQUIRED": (
        "A later QL-V stage requires an existing exact run; setup or an earlier authorized stage must establish it.",
        [{"description": "Inspect the current read-only QL-I status.",
          "command": "task lite:dev:storage:p5:r01:live:status -- --json",
          "effect": "read_only", "authorization_required": False}],
        False, True, False,
    ),
    "QLI_STAGE_EFFECT_UNCERTAIN": (
        "A started effect has no terminal readback; recovery must reconcile the exact transaction before retry.",
        [{"description": "Inspect the durable run without replaying the effect.",
          "command": "task lite:dev:storage:p5:r01:live:status -- --json",
          "effect": "read_only", "authorization_required": False}],
        False, True, True,
    ),
}

def _safe(value: object, limit: int = 180) -> str:
    text = str(value if value is not None else "-")
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text)
    return text[:limit]


def status_label(status: object) -> str:
    value = _safe(status, 80).upper().replace("-", "_")
    return _LABELS.get(value, value or "BLOCKED")


def guidance_for(value: dict[str, Any]) -> dict[str, Any]:
    reasons = [str(item) for item in value.get("reason_codes") or []]
    status = str(value.get("status") or "BLOCKED").upper()
    selected = None
    for priority in ("OS_PREREQUISITE_NONINTERACTIVE_SUDO_REQUIRED",
                     "OS_PREREQUISITE_INSTALL_FAILED",
                     "OS_PREREQUISITE_TRANSACTION_NOT_BOUNDED"):
        if priority in reasons and priority in _GUIDANCE:
            selected = _GUIDANCE[priority]
            break
    if selected is not None:
        summary, actions, retry_safe, preserve, authorization = selected
        return {"summary": summary, "next_actions": actions, "retry_safe": retry_safe,
                "preserve_evidence": preserve, "authorization_required": authorization,
                "reason_codes": reasons, "sanitized": True}
    for reason in reasons:
        key = reason
        if reason.startswith("OS_PREREQUISITE_MISSING:"):
            key = "OS_PREREQUISITE_REQUIRED"
        elif reason.startswith("OS_PREREQUISITE_INVALID:"):
            key = "OS_PREREQUISITE_CUSTODY_INVALID"
        if key in _GUIDANCE:
            selected = _GUIDANCE[key]
            break
    if selected is None and status in {"READY_FOR_QUALIFICATION", "INFRASTRUCTURE_READY", "ENROLLED"}:
        selected = (
            "The protected result is ready for its separately authorized next stage.",
            [{"description": "Inspect the current readiness record before any effectful stage.",
              "command": "task lite:dev:qualification:qtc:status -- --json",
              "effect": "read_only", "authorization_required": False}],
            False, False, False,
        )
    if selected is None and status == "REVIEW_PACKAGE_PREPARED":
        selected = _GUIDANCE["OWNER_AUTHORIZATION_REQUIRED"]
    if selected is None and status == "OWNER_APPROVAL_PREPARED":
        selected = (
            "The Owner approval artifact is prepared for verification only; protected staging and enrollment remain unexecuted.",
            [{"description": "Have the independently controlled staging owner verify the exact signed manifest.",
              "command": "Protected staging required before sudo /opt/pocketlab-qualification/bootstrap/qli-enroll",
              "effect": "owner_controlled_staging", "authorization_required": True}],
            False, True, True,
        )
    if selected is None:
        selected = (
            "No safe automatic action is available from the current disposition.",
            [{"description": "Inspect the current QTC status.",
              "command": "task lite:dev:qualification:qtc:status",
              "effect": "read_only", "authorization_required": False}],
            False, status not in {"VALID", "READY_FOR_QUALIFICATION"}, False,
        )
    summary, actions, retry_safe, preserve, authorization = selected
    return {"summary": summary, "next_actions": actions, "retry_safe": retry_safe,
            "preserve_evidence": preserve, "authorization_required": authorization,
            "reason_codes": reasons, "sanitized": True}


def with_guidance(value: dict[str, Any]) -> dict[str, Any]:
    result = dict(value)
    if not result.get("reason_codes") and result.get("reason_code"):
        result["reason_codes"] = [result["reason_code"]]
    result["guidance"] = guidance_for(result)
    return result


def _color_enabled() -> bool:
    return bool(getattr(sys.stdout, "isatty", lambda: False)()) and not os.environ.get("NO_COLOR") \
        and os.environ.get("TERM") != "dumb"


def _paint(text: str, color: str) -> str:
    return f"{_ANSI[color]}{text}{_ANSI['reset']}" if _color_enabled() else text


def _semantic_color(label: str) -> str:
    if label in {"READY", "VERIFIED", "AUTHORIZED", "RECONCILED", "ENROLLED", "CREATED", "REUSED"}:
        return "green"
    if label in {"PENDING", "NOT STARTED", "SKIPPED"}:
        return "amber"
    if label in {"BLOCKED", "FAILED"}:
        return "red"
    return "blue"


def render_snapshot(value: dict[str, Any], *, title: str, subtitle: str,
                    rows: Iterable[tuple[str, object]]) -> None:
    line = "=" * 72
    print(_paint(line, "blue"))
    print(_paint("  POCKET LAB LITE", "blue"))
    print(f"  {title}")
    print(f"  {subtitle}")
    print(_paint(line, "blue"))
    for name, raw in rows:
        text = _safe(raw)
        statusish = (name.lower() == "status" or text.upper() in _LABELS
                     or text.lower() in {"stage-complete", "recovery-required", "incomplete"})
        label = status_label(raw) if statusish else text
        if statusish:
            label = _paint(f"[{label}]", _semantic_color(label))
            print(f"  {name:<24} {label}")
        else:
            print(f"  {name:<24} {text}")
    print("-")
    guidance = value.get("guidance") or guidance_for(value)
    print(_paint("  NEXT STEPS", "blue"))
    print(f"  {_safe(guidance.get('summary'))}")
    for index, action in enumerate(guidance.get("next_actions") or [], 1):
        print(f"  {index}. {_safe(action.get('description'))}")
        print(f"     {_safe(action.get('command'))} [{_safe(action.get('effect'))}]")
    terminal_guidance = guidance.get("terminal_guidance")
    if isinstance(terminal_guidance, dict):
        print(_paint("  BOUNDED SUDO REPAIR", "amber"))
        print(f"  {_safe(terminal_guidance.get('title'))}")
        print(f"  {_safe(terminal_guidance.get('intro'))}")
        for step in terminal_guidance.get("steps") or []:
            if not isinstance(step, dict):
                continue
            number = _safe(step.get("number"), 12)
            title = _safe(step.get("title"))
            print(_paint(f"  STEP {number} — {title}", "amber"))
            for command in step.get("commands") or []:
                print(f"     $ {_safe(command)}")
            if step.get("note"):
                print(f"     {_safe(step.get('note'))}")
            if step.get("snippet"):
                print(f"     {_safe(step.get('snippet'), 260)}")
        print(_paint("  NOTES", "amber"))
        for note in terminal_guidance.get("notes") or []:
            print(f"  • {_safe(note)}")
    if guidance.get("preserve_evidence"):
        print(_paint("  IMPORTANT  Preserve diagnostic evidence; do not bypass the boundary.", "amber"))
    print("  Production access       denied")
    print("  Qualification execution not started")
    print(_paint(line, "blue"))
