#!/usr/bin/env python3
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 2
MAX_OUTPUT_CHARS = 200_000


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def source_commit() -> str:
    explicit = os.environ.get("SOURCE_COMMIT", "").strip()
    if explicit:
        return explicit
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.stdout.strip() or "uncommitted"
    except Exception:
        return "uncommitted"


def platform_evidence() -> dict[str, str]:
    return {
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "wsl": "true" if "microsoft" in platform.release().lower() else "false",
    }


def sanitize(text: str) -> str:
    text = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", text, flags=re.I)
    text = re.sub(r"nats://[^\s/@:]+:[^\s/@]+@", "nats://[REDACTED]@", text, flags=re.I)
    text = re.sub(
        r"(?i)(authorization|cookie|set-cookie|password|token|secret|credential|api[_-]?key|restic_password|tailscale_auth_key)\s*[:=]\s*[^\s,;]+",
        lambda match: f"{match.group(1)}=[REDACTED]",
        text,
    )
    text = re.sub(r"-----BEGIN [^-\n]*PRIVATE KEY-----.*?-----END [^-\n]*PRIVATE KEY-----", "[REDACTED PRIVATE KEY]", text, flags=re.I | re.S)
    return text[-MAX_OUTPUT_CHARS:]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def p4_source_identity(root: Path) -> tuple[str, str] | None:
    """Observe exact tracked source only; never infer it from SOURCE_COMMIT."""
    try:
        from dev_storage_qualification_preflight import git
        head = git(root, "rev-parse", "HEAD")
        tree = git(root, "rev-parse", head + "^{tree}")
        if (not re.fullmatch(r"[a-f0-9]{40,64}", head)
                or not re.fullmatch(r"[a-f0-9]{40,64}", tree)
                or git(root, "status", "--porcelain", "--untracked-files=no")):
            return None
        return head, tree
    except (ImportError, OSError, ValueError, subprocess.SubprocessError):
        return None


def run_record(name: str, validation_dir: Path, command: list[str], artifact_paths: list[str]) -> int:
    validation_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The real-producer P4 readback path treats validation evidence as a
    # private managed namespace.  ``Path.mkdir`` does not repair an existing
    # directory's mode, so enforce the boundary before any child is opened.
    validation_dir.chmod(0o700)
    commands_dir = validation_dir / "commands"
    commands_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    commands_dir.chmod(0o700)
    canonical = Path(__file__).resolve().parents[3] / ".pocketlab-dev/validation"
    managed = validation_dir.resolve() == canonical
    exact_before = p4_source_identity(canonical.parents[1]) if managed else None
    started_at = utc_now()
    started_monotonic = time.monotonic()
    result = subprocess.run(command, text=True, capture_output=True)
    ended_at = utc_now()
    duration = time.monotonic() - started_monotonic
    payload = {
        "schema_version": SCHEMA_VERSION,
        "name": name,
        "command": command,
        "source_commit": source_commit(),
        "platform": platform_evidence(),
        "started_at": started_at,
        "ended_at": ended_at,
        "exit_code": result.returncode,
        "result": "passed" if result.returncode == 0 else "failed",
        "status": "passed" if result.returncode == 0 else "failed",
        "duration_seconds": round(duration, 3),
        "artifact_paths": sorted(set(artifact_paths)),
        "stdout": sanitize(result.stdout),
        "stderr": sanitize(result.stderr),
    }
    exact_after = p4_source_identity(canonical.parents[1]) if managed else None
    exact = (exact_before is not None and exact_before == exact_after
             and exact_before[0] == payload["source_commit"])
    if managed:
        payload["p4_source_tree"] = exact_before[1] if exact else None
        payload["p4_source_identity_stable"] = exact
    write_json(commands_dir / f"{name}.json", payload)
    if managed and os.environ.get("POCKETLAB_GATE_RECEIPT"):
        try:
            from assurance_run import gate_step
            gate_step(canonical.parents[1], payload)
        except (ImportError, OSError, ValueError, KeyError, TypeError, RuntimeError):
            print("WARNING gate member unavailable", file=sys.stderr)
    # A separately owned, compact observation does not expose raw tool output.
    if managed:
        try:
            from dev_storage_protected import validation_receipt
            from dev_storage_fs import absolute_dir, relative_dir, require_private
            from dev_storage_receipts import atomic_record
            with absolute_dir(canonical) as fd, relative_dir(fd, "p4-receipts", create=True) as target:
                require_private(target)
                upstream = uuid.uuid4().hex
                atomic_record(target, upstream + ".json", validation_receipt(payload), schema="p4-validation-receipt")
            if result.returncode == 0 and exact:
                from dev_storage_component_authority import publish
                root = canonical.parents[1]
                if p4_source_identity(root) == exact_before:
                    publish(root, "security-assurance", upstream)
        except (ImportError, OSError, ValueError, KeyError, TypeError):
            print("WARNING protected validation receipt unavailable; original evidence preserved", file=sys.stderr)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    return result.returncode


def validation_items(validation_dir: Path) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for file in sorted((validation_dir / "commands").glob("*.json")):
        item = json.loads(file.read_text(encoding="utf-8"))
        item["record_path"] = file.as_posix()
        items.append(item)
    return items


def managed_validation_items(root: Path, component_run: str, validation_dir: Path,
                             *, consumer_id="p4-assurance-report-reader") -> list[dict[str, Any]]:
    """Read validation command records under the exact component lease.

    The command records are raw local evidence and remain private.  This
    helper only provides a supported reader boundary for the bounded report
    and comparison projections; the durable C1 reference stays active through
    the complete directory read.
    """
    if not re.fullmatch(r"[a-f0-9]{32}", str(component_run)):
        raise ValueError("P4_VALIDATION_COMPONENT_RUN_INVALID")
    root = Path(root).resolve()
    validation_dir = Path(validation_dir).resolve()
    if validation_dir != root / ".pocketlab-dev" / "validation":
        raise ValueError("P4_VALIDATION_READER_SCOPE_INVALID")
    from dev_storage_component_authority import expected
    from dev_storage_fs import absolute_dir, identity, relative_dir
    from dev_storage_receipts import record
    import dev_storage_profiles as profiles
    import dev_storage_references as references
    base = profiles.COMPONENTS["security-assurance"][1]
    with absolute_dir(root) as repo, references.consumer_read_leases(
            repo, [(base, component_run)], consumer_id=consumer_id,
            dependency_root=root) as leased:
        namespace, fd = leased[(base, component_run)]
        owner = record(fd, "owner.json", "p4-component-owner")
        if owner != expected(repo, root, fd, "security-assurance", owner["upstream_run_id"]):
            raise ValueError("P4_VALIDATION_READER_PROVENANCE_CHANGED")
        result = validation_items(validation_dir)
        with relative_dir(namespace, component_run, private=True) as current:
            if identity(current) != identity(fd):
                raise ValueError("P4_VALIDATION_READER_PROVENANCE_CHANGED")
        return result


def write_validation_indexes(validation_dir: Path, items: list[dict[str, Any]], allure_output: Path) -> None:
    passed = sum(item.get("status") == "passed" for item in items)
    failed = sum(item.get("status") != "passed" for item in items)
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": utc_now(),
        "source_commit": source_commit(),
        "platform": platform_evidence(),
        "commands": [
            {
                "name": item.get("name"),
                "command": item.get("command", []),
                "started_at": item.get("started_at"),
                "ended_at": item.get("ended_at"),
                "exit_code": item.get("exit_code"),
                "result": item.get("result", item.get("status")),
                "artifact_paths": item.get("artifact_paths", []),
                "record_path": item.get("record_path"),
                # Preserve producer-observed identity. The index may span multiple checkouts.
                "source_commit": item.get("source_commit"),
                "p4_source_tree": item.get("p4_source_tree"),
                "p4_source_identity_stable": item.get("p4_source_identity_stable") is True,
            }
            for item in items
        ],
    }
    readiness = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": manifest["generated_at"],
        "source_commit": manifest["source_commit"],
        "status": "passed" if items and failed == 0 else ("failed" if failed else "not_run"),
        "passed": passed,
        "failed": failed,
        "total": len(items),
        "gates": {str(item.get("name")): item.get("result", item.get("status")) for item in items},
    }
    artifacts = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": manifest["generated_at"],
        "source_commit": manifest["source_commit"],
        "allure_results": allure_output.as_posix(),
        "records": [item.get("record_path") for item in items],
        "artifacts": sorted({path for item in items for path in item.get("artifact_paths", [])}),
    }
    write_json(validation_dir / "validation-manifest.json", manifest)
    write_json(validation_dir / "readiness-matrix.json", readiness)
    write_json(validation_dir / "test-artifact-index.json", artifacts)


def allure(validation_dir: Path, output: Path, *, root: Path | None = None,
           component_run: str | None = None) -> int:
    output.mkdir(parents=True, exist_ok=True)
    for stale in output.glob("*-result.json"):
        stale.unlink()
    items = (managed_validation_items(root, component_run, validation_dir)
             if component_run is not None and root is not None
             else validation_items(validation_dir))
    for item in items:
        identifier = str(uuid.uuid5(uuid.NAMESPACE_URL, f"pocketlab-lite:{item['name']}"))
        started = item.get("started_at")
        ended = item.get("ended_at")
        try:
            start_ms = int(dt.datetime.fromisoformat(str(started).replace("Z", "+00:00")).timestamp() * 1000)
            stop_ms = int(dt.datetime.fromisoformat(str(ended).replace("Z", "+00:00")).timestamp() * 1000)
        except Exception:
            stop_ms = int(time.time() * 1000)
            start_ms = stop_ms - int(float(item.get("duration_seconds", 0)) * 1000)
        status = "passed" if item.get("status") == "passed" else "failed"
        attachments = []
        for artifact in item.get("artifact_paths", []):
            attachments.append({"name": Path(artifact).name, "source": artifact, "type": "text/plain"})
        result = {
            "uuid": identifier,
            "historyId": hashlib.sha256(item["name"].encode()).hexdigest(),
            "testCaseId": item["name"],
            "name": item["name"],
            "fullName": f"Pocket Lab Lite validation::{item['name']}",
            "status": status,
            "statusDetails": {"message": item.get("stderr", "")[:4000]},
            "stage": "finished",
            "start": start_ms,
            "stop": stop_ms,
            "labels": [
                {"name": "suite", "value": "Pocket Lab Lite"},
                {"name": "feature", "value": "Development documentation platform"},
                {"name": "audience", "value": "development"},
                {"name": "sourceCommit", "value": str(item.get("source_commit", "uncommitted"))},
                {"name": "platform", "value": str(item.get("platform", {}).get("system", "unknown"))},
            ],
            "parameters": [{"name": "command", "value": " ".join(item.get("command", []))}],
            "attachments": attachments,
        }
        write_json(output / f"{identifier}-result.json", result)
    write_validation_indexes(validation_dir, items, output)
    print(f"Generated {len(items)} Allure-compatible result files and validation indexes in {output}")
    return 0


def html_report(validation_dir: Path, output: Path, *, root: Path | None = None,
                component_run: str | None = None) -> int:
    """Generate a dependency-free bounded HTML index over Allure-compatible records.

    This is intentionally not presented as the upstream Allure UI. When an
    independently provisioned pinned Allure CLI is present, operators can run
    `allure generate allure-results --clean -o allure-report` instead.
    """
    items = (managed_validation_items(root, component_run, validation_dir)
             if component_run is not None and root is not None
             else validation_items(validation_dir))
    output.mkdir(parents=True, exist_ok=True)
    rows = []
    for item in items:
        name = str(item.get("name", "unnamed"))
        status = str(item.get("status", "unknown"))
        command = " ".join(str(part) for part in item.get("command", []))
        rows.append(f"<tr><td>{name}</td><td>{status}</td><td><code>{command}</code></td><td>{item.get('duration_seconds', '')}</td></tr>")
    html = """<!doctype html><meta charset=\"utf-8\"><title>Pocket Lab Lite validation evidence</title>
<style>body{font:16px system-ui;max-width:1200px;margin:auto;padding:2rem}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:.5rem;text-align:left}code{white-space:pre-wrap}</style>
<h1>Pocket Lab Lite validation evidence</h1>
<p>This bounded report is generated from Allure-compatible JSON records. It is not the upstream Allure UI.</p>
<table><thead><tr><th>Gate</th><th>Result</th><th>Command</th><th>Seconds</th></tr></thead><tbody>""" + "".join(rows) + "</tbody></table>\n"
    (output / "index.html").write_text(html, encoding="utf-8")
    print(f"Generated bounded validation HTML index at {output / 'index.html'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("--name", required=True)
    run_parser.add_argument("--validation-dir", default=".pocketlab-dev/validation")
    run_parser.add_argument("--artifact", action="append", default=[])
    run_parser.add_argument("remainder", nargs=argparse.REMAINDER)
    allure_parser = sub.add_parser("allure")
    allure_parser.add_argument("--validation-dir", default=".pocketlab-dev/validation")
    allure_parser.add_argument("--output", default="allure-results")
    allure_parser.add_argument("--component-run")
    html_parser = sub.add_parser("html")
    html_parser.add_argument("--validation-dir", default=".pocketlab-dev/validation")
    html_parser.add_argument("--output", default="allure-report")
    html_parser.add_argument("--component-run")
    args = parser.parse_args()
    if args.command == "run":
        command = args.remainder
        if command and command[0] == "--":
            command = command[1:]
        if not command:
            raise SystemExit("No command supplied after --")
        return run_record(args.name, Path(args.validation_dir), command, list(args.artifact))
    if args.command == "html":
        return html_report(Path(args.validation_dir), Path(args.output),
                           root=Path(__file__).resolve().parents[3],
                           component_run=args.component_run)
    return allure(Path(args.validation_dir), Path(args.output),
                  root=Path(__file__).resolve().parents[3],
                  component_run=args.component_run)


if __name__ == "__main__":
    raise SystemExit(main())
