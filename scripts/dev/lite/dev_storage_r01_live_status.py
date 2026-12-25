#!/usr/bin/env python3
"""Read-only QL-I source status. Historical Q-R evidence is not live authority."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
HISTORICAL_PUBLICATION = "be772bf4acb1f95c17acec02ccd1b57235f333b8"
AUDIT = "contracts/dev-storage/audit/r01-001-q/"
MAX_RECORD = 256 * 1024
REQUIREMENTS = ("R01-001", "R01-016", "R01-026")
GATES = ("Q-G08", "Q-G13", "Q-G28", "QR-G11", "QR-G17")
FINDINGS = ("R01-001-F002", "R01-001-F003", "R01-001-F004")
CHECKS = (
    ("Qualification policy custody", "Blocked", "QLI_TRUSTED_POLICY_NOT_INTEGRATED"),
    ("Ephemeral machine authority", "Blocked", "QLI_MACHINE_GRANT_NOT_INTEGRATED"),
    ("Live GitHub producer", "Blocked", "QLI_LIVE_PRODUCER_NOT_INTEGRATED"),
    ("Live PyPI producer", "Blocked", "QLI_LIVE_PRODUCER_NOT_INTEGRATED"),
    ("Independent anchor", "Blocked", "QLI_INDEPENDENT_ANCHOR_NOT_INTEGRATED"),
    ("Coordinated-runtime cutover", "Blocked", "QLI_OWNER_CUTOVER_NOT_INTEGRATED"),
    ("Host setup and credential lifecycle", "Blocked", "QLI_HOST_SETUP_NOT_INTEGRATED"),
    ("Run-state and recovery", "Blocked", "QLI_RESUME_NOT_INTEGRATED"),
)


def git(root: Path, *args: str) -> str:
    # No inherited Git directory/index overrides or optional write locks.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull)
    result = subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
         "-C", str(root), *args], env=env, capture_output=True, timeout=15,
        check=True)
    if len(result.stdout) > MAX_RECORD:
        raise ValueError("QLI_GIT_OUTPUT_LIMIT")
    return result.stdout.decode("utf-8").strip()


def oid(value: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("QLI_SOURCE_IDENTITY_INVALID")
    return value


def historical_record(root: Path, name: str) -> dict:
    spec = HISTORICAL_PUBLICATION + ":" + AUDIT + name
    if not 0 < int(git(root, "cat-file", "-s", spec)) <= MAX_RECORD:
        raise ValueError("QLI_HISTORICAL_RECORD_LIMIT")
    value = json.loads(git(root, "show", spec))
    if not isinstance(value, dict):
        raise ValueError("QLI_HISTORICAL_RECORD_INVALID")
    return value


def selected(rows: list, ids: tuple, key: str, status_key: str) -> dict:
    result = {}
    for identifier in ids:
        found = [row for row in rows if row.get(key) == identifier]
        if len(found) != 1 or found[0].get(status_key) != "PARTIAL":
            raise ValueError("QLI_HISTORICAL_RECORD_MISMATCH")
        result[identifier] = found[0][status_key]
    return result


def historical(root: Path) -> dict:
    top = Path(git(root, "rev-parse", "--show-toplevel")).resolve()
    if top != root.resolve():
        raise ValueError("QLI_WORKSPACE_ROOT_INVALID")
    summary = historical_record(root, "qr-qualification-summary.json")
    requirements = historical_record(root, "qr-requirement-qualification.json")
    gates = historical_record(root, "qr-closure-gates.json")
    findings = historical_record(root, "qr-finding-qualification.json")
    tested = summary["final_tested_implementation"]
    commit, tree = oid(tested["commit"]), oid(tested["tree"])
    if summary["overall_status"] != "PARTIAL":
        raise ValueError("QLI_HISTORICAL_RECORD_MISMATCH")
    for record in (requirements, gates, findings):
        if (record["qualified_commit"], record["qualified_tree"]) != (commit, tree):
            raise ValueError("QLI_HISTORICAL_IDENTITY_MISMATCH")
    return {
        "publication_commit": HISTORICAL_PUBLICATION,
        "tested_commit": commit,
        "tested_tree": tree,
        "overall_status": "PARTIAL",
        "requirements": selected(requirements["requirements"], REQUIREMENTS, "id", "result"),
        "findings": selected(findings["findings"], FINDINGS, "finding_id", "result"),
        "gates": selected(gates["original_q_gates"] + gates["supplemental_qr_gates"],
                          GATES, "id", "status"),
        "current_qualification_evidence": False,
    }


def status(root: Path = ROOT) -> dict:
    rows = [{"label": label, "status": state, "reason_code": reason}
            for label, state, reason in CHECKS]
    report = {
        "schema_version": "pocketlab-lite.r01-ql-i-source-status/v1",
        "status": "blocked",
        "source_identity": None,
        "historical_qualification": None,
        "environment": "not_inspected",
        "run_identity": None,
        "current_qualification": "not_established",
        "checks": rows,
        "host_changes_required": None,
        "host_changes_applied": False,
        "human_interaction_required": None,
        "production_access": False,
        "execution_authorization": False,
        "reason_codes": [row["reason_code"] for row in rows],
        "next_action": "Complete missing QL-I source and obtain independent qualification authorization.",
    }
    try:
        top = Path(git(root, "rev-parse", "--show-toplevel")).resolve()
        if top != root.resolve():
            raise ValueError("QLI_WORKSPACE_ROOT_INVALID")
        head = oid(git(root, "rev-parse", "HEAD"))
        tree = oid(git(root, "rev-parse", head + "^{tree}"))
        # Compare tracked changes only; no unbounded untracked-directory walk.
        dirty = bool(git(root, "status", "--porcelain", "--untracked-files=no"))
        if oid(git(root, "rev-parse", "HEAD")) != head:
            raise ValueError("QLI_SOURCE_MOVED")
        report["source_identity"] = {
            "commit": head, "tree": tree, "tracked_changes": dirty,
            "untracked_files_inspected": False,
        }
    except (OSError, ValueError, subprocess.SubprocessError):
        report["reason_codes"].append("QLI_SOURCE_IDENTITY_UNAVAILABLE")
    try:
        report["historical_qualification"] = historical(root)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        report["reason_codes"].append("QLI_HISTORICAL_EVIDENCE_UNAVAILABLE")
    return report


def render(report: dict, stream, environ=None, width=None) -> str:
    env = os.environ if environ is None else environ
    tty = stream.isatty()
    color = tty and "NO_COLOR" not in env and env.get("TERM") not in ("", "dumb", None)
    try:
        "─".encode(stream.encoding or "ascii")
        rule, marker = "─", "!"
    except (LookupError, UnicodeError):
        rule, marker = "-", "!"
    width = max(12, min(70, width or shutil.get_terminal_size((70, 24)).columns))
    def style(text, ansi):
        return "\x1b[" + ansi + "m" + text + "\x1b[0m" if color else text
    lines = [style("POCKET LAB LITE", "1;36"), "R01 Live Qualification - Source Status",
             rule * width]
    identity = report.get("source_identity")
    if identity:
        lines += ["Current commit: " + identity["commit"],
                  "Current tree:   " + identity["tree"],
                  "Tracked changes: " + ("yes" if identity["tracked_changes"] else "no")]
    else:
        lines.append("Current source: unavailable")
    for row in report["checks"]:
        label, state = marker + " " + row["label"], row["status"]
        if len(label) + len(state) + 2 <= width:
            lines.append(label.ljust(width - len(state)) + style(state, "33"))
        else:
            lines.extend((label, "  " + style(state, "33")))
    lines += [rule * width, style("QUALIFICATION BLOCKED", "1;33"),
              "Historical Q-R: " + ("PARTIAL (not current evidence)" if
                  report["historical_qualification"] else "unavailable"),
              "Production execution: false", "Host readiness: not inspected",
              report["next_action"]]
    return "\n".join(lines)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit only structured source status")
    args = parser.parse_args(argv)
    report = status()
    print(json.dumps(report, sort_keys=True, separators=(",", ":")) if args.json
          else render(report, sys.stdout))
    # This partial implementation cannot establish operational readiness.
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
