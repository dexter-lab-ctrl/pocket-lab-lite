#!/usr/bin/env python3
"""Bounded one-time native prerequisite installation for QL-I/QTC.

This module is intentionally an unprivileged coordinator. It may invoke only
the fixed apt-get transaction below through non-interactive sudo; it never runs
repository code as root, changes sudoers, enables a firewall, or establishes
qualification state. Ordinary qualification calls :func:`status` only.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import stat
import subprocess
from typing import Iterable

from qualification_cli import render_snapshot, with_guidance


APT_GET = Path("/usr/bin/apt-get")
APT_CACHE = Path("/usr/bin/apt-cache")
DPKG_QUERY = Path("/usr/bin/dpkg-query")
SUDO = Path("/usr/bin/sudo")
SYSTEMCTL = Path("/usr/bin/systemctl")
PACKAGE = "nftables"
STATUS_VERSION = "pocketlab-lite.os-prerequisites/v1"
SIMULATION_ARGS = ("-s", "--no-remove", "--no-install-recommends", "install", PACKAGE)
INSTALL_ARGS = ("--yes", "--no-remove", "--no-install-recommends", "install", PACKAGE)
UPDATE_ARGS = ("update",)
_INSTALL_RE = re.compile(r"^Inst\s+([^\s(]+)")
_SUMMARY_RE = re.compile(r"(\d+) upgraded, (\d+) newly installed, (\d+) to remove")


class PrerequisiteError(ValueError):
    """Raised for a bounded, attributable prerequisite failure."""


_SUDO_AUTHORIZATION_TERMINAL_GUIDANCE = {
    "title": "Repair the exact bounded sudo authorization",
    "intro": "An OS Owner must authorize only the fixed nftables installation command. Keep this rule command-specific; do not grant broad sudo access.",
    "steps": [
        {
            "number": 1,
            "title": "Confirm the active username",
            "commands": ["whoami"],
            "note": "Use the exact username printed by whoami in the sudoers rule below.",
        },
        {
            "number": 2,
            "title": "Open the bounded sudoers file",
            "commands": ["sudo visudo -f /etc/sudoers.d/99-pocketlab-os-setup"],
            "note": "Add the following line, replacing <username> with the exact output from whoami:",
            "snippet": "<username> ALL=(root) NOPASSWD: NOSETENV: /usr/bin/apt-get --yes --no-remove --no-install-recommends install nftables",
        },
        {
            "number": 3,
            "title": "Save and exit",
            "commands": [],
            "note": "Save the sudoers file and exit visudo after the bounded rule has been added.",
        },
        {
            "number": 4,
            "title": "Validate the sudoers configuration",
            "commands": [
                "sudo chmod 0440 /etc/sudoers.d/99-pocketlab-os-setup",
                "sudo visudo -c",
                "sudo cat /etc/sudoers.d/99-pocketlab-os-setup",
                "sudo -k",
            ],
        },
        {
            "number": 5,
            "title": "Check the exact command-specific permission",
            "commands": [
                "sudo -n -l -- /usr/bin/apt-get --yes --no-remove --no-install-recommends install nftables",
            ],
            "note": "This checks authorization without installing nftables.",
        },
    ],
    "notes": [
        "sudo-rs may still require authentication while listing permissions; the definitive check is execution of the exact authorized installation command.",
        "Do not use unrelated probes such as sudo -n true or sudo -n -v as the authorization test.",
        "After the configuration is verified, retry: task lite:dev:qualification:setup:os -- --json",
    ],
}


def _with_guidance(value: dict) -> dict:
    """Attach module-owned sudo repair steps to the actual prerequisite output."""
    result = with_guidance(value)
    reasons = result.get("reason_codes") or []
    if "OS_PREREQUISITE_NONINTERACTIVE_SUDO_REQUIRED" in reasons:
        result["guidance"] = {
            **(result.get("guidance") or {}),
            "terminal_guidance": _SUDO_AUTHORIZATION_TERMINAL_GUIDANCE,
        }
    return result


def _command_exists(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)


def _safe_output(value: str, limit: int = 4096) -> str:
    return " ".join(value.replace("\x00", " ").split())[:limit]


def _environment() -> dict[str, str]:
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C",
            "DEBIAN_FRONTEND": "noninteractive"}


def _run(command: Iterable[str], *, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(command), check=False, timeout=timeout, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env=_environment(),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise PrerequisiteError("OS_PREREQUISITE_COMMAND_UNAVAILABLE") from exc


def _run_apt(args: tuple[str, ...], *, privileged: bool,
             timeout: int = 120) -> subprocess.CompletedProcess[str]:
    if not _command_exists(APT_GET):
        raise PrerequisiteError("OS_PREREQUISITE_APT_GET_UNAVAILABLE")
    command = [str(APT_GET), *args]
    if privileged:
        if not _command_exists(SUDO):
            raise PrerequisiteError("OS_PREREQUISITE_SUDO_UNAVAILABLE")
        # The command after sudo is fixed to apt-get; no shell, interpreter or
        # repository-controlled helper is ever executed with privilege.
        command = [str(SUDO), "-n", "--", *command]
    return _run(command, timeout=timeout)


def _read_command(command: tuple[str, ...], *, timeout: int = 30) -> dict:
    result = _run(command, timeout=timeout)
    return {"exit_status": result.returncode,
            "stdout": _safe_output(result.stdout),
            "stderr": _safe_output(result.stderr)}


def _native_inventory() -> list[dict]:
    try:
        import qualification_trust_capsule as qtc
        return qtc._native_prerequisites()
    except (ImportError, OSError, ValueError, TypeError, KeyError) as exc:
        raise PrerequisiteError("OS_PREREQUISITE_NATIVE_INVENTORY_UNAVAILABLE") from exc


def _package_state() -> dict:
    query = (_read_command((str(DPKG_QUERY), "-W",
                            "-f=${Package}\\t${Version}\\t${Architecture}\\t${Status}",
                            PACKAGE)) if _command_exists(DPKG_QUERY) else
             {"exit_status": 127, "stdout": "", "stderr": "dpkg-query unavailable"})
    policy = (_read_command((str(APT_CACHE), "policy", PACKAGE)) if _command_exists(APT_CACHE) else
              {"exit_status": 127, "stdout": "", "stderr": "apt-cache unavailable"})
    match = re.search(r"Candidate:\s+([^\s]+)", policy["stdout"])
    return {"query": query, "policy": policy,
            "candidate": match.group(1) if match else None}


def _service_state() -> dict:
    if not _command_exists(SYSTEMCTL):
        return {"available": False, "enabled": "unavailable", "active": "unavailable"}
    enabled = _read_command((str(SYSTEMCTL), "is-enabled", PACKAGE))
    active = _read_command((str(SYSTEMCTL), "is-active", PACKAGE))
    return {"available": True, "enabled": enabled["stdout"] or "inactive",
            "active": active["stdout"] or "inactive"}


def _missing_or_invalid(inventory: list[dict]) -> tuple[list[str], list[str]]:
    missing = [item["name"] for item in inventory
               if item.get("required") and item.get("status") == "missing"]
    invalid = [item["name"] for item in inventory
               if item.get("required") and item.get("status") not in {"verified", "missing"}]
    return missing, invalid


def _base_result(inventory: list[dict], package: dict, *, status: str,
                 reason_codes: list[str] | None = None) -> dict:
    return _with_guidance({
        "schema_version": STATUS_VERSION, "status": status, "package": package,
        "native_prerequisites": inventory, "service": _service_state(),
        "authorized_operations": [], "production_access": False,
        "qualification_execution": "not_started",
        "reason_codes": sorted(set(reason_codes or [])), "sanitized": True,
    })


def status() -> dict:
    """Read current prerequisite state without sudo or host mutation."""
    try:
        inventory = _native_inventory()
        package = _package_state()
    except PrerequisiteError as exc:
        return _with_guidance({
            "schema_version": STATUS_VERSION,
            "status": "OS_PREREQUISITE_STATUS_UNAVAILABLE",
            "package": {"name": PACKAGE}, "native_prerequisites": [],
            "authorized_operations": [], "production_access": False,
            "qualification_execution": "not_started", "reason_codes": [str(exc)],
            "sanitized": True,
        })
    missing, invalid = _missing_or_invalid(inventory)
    if invalid:
        return _base_result(inventory, package, status="OS_PREREQUISITE_CUSTODY_INVALID",
                            reason_codes=["OS_PREREQUISITE_CUSTODY_INVALID"] +
                            ["OS_PREREQUISITE_INVALID:" + name for name in invalid])
    if missing:
        return _base_result(inventory, package, status="OS_PREREQUISITE_REQUIRED",
                            reason_codes=["OS_PREREQUISITE_REQUIRED"] +
                            ["OS_PREREQUISITE_MISSING:" + name for name in missing])
    return _base_result(inventory, package, status="OS_PREREQUISITES_READY")


def _simulation_packages(output: str) -> tuple[list[str], dict[str, int]]:
    packages = [_INSTALL_RE.match(line).group(1)
                for line in output.splitlines() if _INSTALL_RE.match(line)]
    summary = _SUMMARY_RE.search(output)
    if summary is None:
        raise PrerequisiteError("OS_PREREQUISITE_TRANSACTION_SUMMARY_MISSING")
    counts = {"upgraded": int(summary.group(1)),
              "newly_installed": int(summary.group(2)),
              "removed": int(summary.group(3))}
    if counts["upgraded"] or counts["removed"]:
        raise PrerequisiteError("OS_PREREQUISITE_TRANSACTION_NOT_BOUNDED")
    if PACKAGE not in packages:
        raise PrerequisiteError("OS_PREREQUISITE_TRANSACTION_MISSING_NFTABLES")
    return packages, counts


def _simulate() -> dict:
    result = _run_apt(SIMULATION_ARGS, privileged=False)
    if result.returncode != 0:
        raise PrerequisiteError("OS_PREREQUISITE_TRANSACTION_SIMULATION_FAILED")
    packages, counts = _simulation_packages(result.stdout)
    return {"command": [str(APT_GET), *SIMULATION_ARGS], "packages": packages,
            "counts": counts, "exit_status": result.returncode}


def _refresh_indexes() -> dict:
    result = _run_apt(UPDATE_ARGS, privileged=True, timeout=300)
    operation = {"argv": [str(SUDO), "-n", "--", str(APT_GET), *UPDATE_ARGS],
                 "purpose": "refresh existing trusted OS package indexes",
                 "exit_status": result.returncode}
    if result.returncode != 0:
        stderr = result.stderr.lower()
        reason = ("OS_PREREQUISITE_NONINTERACTIVE_SUDO_REQUIRED"
                  if "interactive authentication" in stderr or "password" in stderr
                  else "OS_PREREQUISITE_PACKAGE_INDEX_REFRESH_FAILED")
        raise PrerequisiteError(reason)
    return operation


def install() -> dict:
    """Install only nftables through the fixed noninteractive apt transaction."""
    if os.geteuid() == 0:
        return _with_guidance({
            "schema_version": STATUS_VERSION,
            "status": "OS_PREREQUISITE_ROOT_INVOCATION_FORBIDDEN",
            "package": {"name": PACKAGE}, "native_prerequisites": [],
            "authorized_operations": [], "production_access": False,
            "qualification_execution": "not_started",
            "reason_codes": ["OS_PREREQUISITE_ROOT_INVOCATION_FORBIDDEN"],
            "sanitized": True,
        })
    before = status()
    if before.get("status") == "OS_PREREQUISITES_READY":
        before["installation"] = "already_ready"
        return before
    if before.get("status") != "OS_PREREQUISITE_REQUIRED":
        return _with_guidance({**before, "status": "OS_PREREQUISITE_INSTALLATION_BLOCKED",
                              "installation": "blocked",
                              "reason_codes": sorted(set([
                                  *(before.get("reason_codes") or []),
                                  "OS_PREREQUISITE_INSTALLATION_SCOPE_INVALID",
                              ]))})
    inventory = before.get("native_prerequisites") or []
    missing, invalid = _missing_or_invalid(inventory)
    if invalid or any(name != "nft" for name in missing):
        return _with_guidance({**before,
            "status": "OS_PREREQUISITE_INSTALLATION_BLOCKED",
            "reason_codes": sorted(set([*(before.get("reason_codes") or []),
                                         "OS_PREREQUISITE_INSTALLATION_SCOPE_INVALID"])),
        })
    operations: list[dict] = []
    try:
        try:
            transaction = _simulate()
        except PrerequisiteError as exc:
            if str(exc) != "OS_PREREQUISITE_TRANSACTION_SIMULATION_FAILED":
                raise
            package = _package_state()
            if package.get("candidate") in {None, "(none)"}:
                operations.append(_refresh_indexes())
                transaction = _simulate()
            else:
                raise
        result = _run_apt(INSTALL_ARGS, privileged=True, timeout=600)
        operations.append({"argv": [str(SUDO), "-n", "--", str(APT_GET), *INSTALL_ARGS],
                           "purpose": "install nftables and apt-resolved required dependencies",
                           "exit_status": result.returncode})
        if result.returncode != 0:
            stderr = result.stderr.lower()
            reason = ("OS_PREREQUISITE_NONINTERACTIVE_SUDO_REQUIRED"
                      if "interactive authentication" in stderr or "password" in stderr
                      else "OS_PREREQUISITE_INSTALL_FAILED")
            return _with_guidance({**before, "status": "OS_PREREQUISITE_INSTALLATION_BLOCKED",
                                  "installation": "failed", "transaction": transaction,
                                  "authorized_operations": operations,
                                  "reason_codes": sorted(set([*(before.get("reason_codes") or []), reason]))})
    except PrerequisiteError as exc:
        return _with_guidance({**before, "status": "OS_PREREQUISITE_INSTALLATION_BLOCKED",
                              "installation": "blocked", "authorized_operations": operations,
                              "reason_codes": sorted(set([*(before.get("reason_codes") or []), str(exc)]))})
    after = status()
    after["installation"] = "installed"
    after["transaction"] = transaction
    after["authorized_operations"] = operations
    if after.get("status") != "OS_PREREQUISITES_READY":
        after["status"] = "OS_PREREQUISITE_INSTALLATION_BLOCKED"
        after["reason_codes"] = sorted(set([*(after.get("reason_codes") or []),
                                             "OS_PREREQUISITE_INSTALLATION_NOT_VERIFIED"]))
    return _with_guidance(after)


def render(value: dict, *, command: str) -> None:
    render_snapshot(value, title="Pocket Lab Lite OS prerequisites",
                    subtitle="One-time bounded host maintenance; qualification remains separate",
                    rows=(
        ("Operation", command), ("Status", value.get("status", "BLOCKED")),
        ("Package", PACKAGE), ("Installation", value.get("installation", "read-only")),
        ("Native prerequisites", "verified" if value.get("status") == "OS_PREREQUISITES_READY" else "blocked"),
        ("Sudo mode", "noninteractive"),
        ("Qualification", value.get("qualification_execution", "not started")),
        ("Reason codes", ", ".join(value.get("reason_codes") or []) or "none"),
    ))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("status", "install"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    value = status() if args.command == "status" else install()
    if args.json:
        import dev_storage_policy as policy
        print(policy.canonical(value).decode())
    else:
        render(value, command=args.command)
    return 0 if value.get("status") == "OS_PREREQUISITES_READY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
