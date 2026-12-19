"""Bounded tests for the one-time native prerequisite coordinator."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
LITE = ROOT / "scripts/dev/lite"
if str(LITE) not in sys.path:
    sys.path.insert(0, str(LITE))

import qualification_os_prerequisites as prerequisites


def _inventory(*, nft: str = "missing") -> list[dict]:
    return [
        {"name": name, "path": "/usr/bin/" + name, "required": True,
         "status": nft if name == "nft" else "verified", "reason": "",
         "resolved_path": None if name == "nft" and nft != "verified" else "/usr/bin/" + name,
         "sha256": None if name == "nft" and nft != "verified" else "a" * 64,
         "chain": [] if name == "nft" and nft != "verified" else [{"path": "/usr/bin/" + name}]}
        for name in ("git", "systemctl", "ip", "nft", "nsenter")
    ]


def test_install_command_is_fixed_noninteractive_apt_only():
    assert prerequisites.SIMULATION_ARGS == (
        "-s", "--no-remove", "--no-install-recommends", "install", "nftables")
    assert prerequisites.INSTALL_ARGS == (
        "--yes", "--no-remove", "--no-install-recommends", "install", "nftables")
    source = (ROOT / "scripts/dev/lite/run-r01-live-qualification.py").read_text()
    assert "sudo" not in source.lower()


def test_simulation_rejects_upgrade_or_removal():
    output = "0 upgraded, 1 newly installed, 1 to remove\nInst nftables (1 amd64)"
    with pytest.raises(prerequisites.PrerequisiteError,
                       match="OS_PREREQUISITE_TRANSACTION_NOT_BOUNDED"):
        prerequisites._simulation_packages(output)


def test_simulation_requires_nftables():
    output = "0 upgraded, 1 newly installed, 0 to remove\nInst libnftnl11 (1 amd64)"
    with pytest.raises(prerequisites.PrerequisiteError,
                       match="OS_PREREQUISITE_TRANSACTION_MISSING_NFTABLES"):
        prerequisites._simulation_packages(output)


def test_status_is_read_only_and_reports_missing_native_prerequisite(monkeypatch):
    monkeypatch.setattr(prerequisites, "_native_inventory", lambda: _inventory())
    monkeypatch.setattr(prerequisites, "_package_state", lambda: {"candidate": "1"})
    monkeypatch.setattr(prerequisites, "_service_state", lambda: {"available": False})
    result = prerequisites.status()
    assert result["status"] == "OS_PREREQUISITE_REQUIRED"
    assert "OS_PREREQUISITE_MISSING:nft" in result["reason_codes"]
    assert result["authorized_operations"] == []


def test_install_never_runs_as_root(monkeypatch):
    monkeypatch.setattr(prerequisites.os, "geteuid", lambda: 0)
    result = prerequisites.install()
    assert result["status"] == "OS_PREREQUISITE_ROOT_INVOCATION_FORBIDDEN"
    assert result["authorized_operations"] == []


def test_install_skips_privilege_when_prerequisites_are_ready(monkeypatch):
    ready = {
        "status": "OS_PREREQUISITES_READY", "reason_codes": [],
        "authorized_operations": [], "native_prerequisites": _inventory(nft="verified"),
    }
    monkeypatch.setattr(prerequisites.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(prerequisites, "status", lambda: dict(ready))
    monkeypatch.setattr(prerequisites, "_run_apt",
                        lambda *args, **kwargs: pytest.fail("already-ready path must not use apt"))
    result = prerequisites.install()
    assert result["status"] == "OS_PREREQUISITES_READY"
    assert result["installation"] == "already_ready"


def test_install_reports_noninteractive_sudo_failure(monkeypatch):
    before = {
        "status": "OS_PREREQUISITE_REQUIRED", "reason_codes": ["OS_PREREQUISITE_REQUIRED"],
        "authorized_operations": [], "native_prerequisites": _inventory(),
        "package": {"name": "nftables"},
    }
    monkeypatch.setattr(prerequisites.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(prerequisites, "status", lambda: dict(before))
    monkeypatch.setattr(prerequisites, "_simulate", lambda: {
        "packages": ["nftables"],
        "counts": {"upgraded": 0, "newly_installed": 1, "removed": 0},
    })

    def fail_install(args, *, privileged, timeout=120):
        assert privileged is True
        return type("Result", (), {
            "returncode": 1, "stdout": "",
            "stderr": "sudo: interactive authentication is required",
        })()

    monkeypatch.setattr(prerequisites, "_run_apt", fail_install)
    result = prerequisites.install()
    assert result["status"] == "OS_PREREQUISITE_INSTALLATION_BLOCKED"
    assert "OS_PREREQUISITE_NONINTERACTIVE_SUDO_REQUIRED" in result["reason_codes"]


def test_noninteractive_sudo_guidance_is_generic_and_terminal_friendly(capsys):
    value = prerequisites._with_guidance({
        "status": "OS_PREREQUISITE_INSTALLATION_BLOCKED",
        "reason_codes": ["OS_PREREQUISITE_NONINTERACTIVE_SUDO_REQUIRED"],
    })
    terminal = value["guidance"]["terminal_guidance"]
    rendered = str(terminal)
    assert "whoami" in rendered
    assert "<username> ALL=(root) NOPASSWD: NOSETENV:" in rendered
    assert "sudo -n -l -- /usr/bin/apt-get --yes --no-remove --no-install-recommends install nftables" in rendered
    assert "sudo -n true" in rendered
    assert "sudo -n -v" in rendered
    assert "dj" not in rendered

    prerequisites.render(value, command="install")
    output = capsys.readouterr().out
    assert "BOUNDED SUDO REPAIR" in output
    assert "STEP 1" in output
    assert "whoami" in output
    assert "<username> ALL=(root)" in output
    assert "dj" not in output


def test_install_runs_only_reviewed_transaction_and_verifies_after_state(monkeypatch):
    before = {
        "status": "OS_PREREQUISITE_REQUIRED", "reason_codes": ["OS_PREREQUISITE_REQUIRED"],
        "authorized_operations": [], "native_prerequisites": _inventory(),
        "package": {"name": "nftables"},
    }
    after = {
        "status": "OS_PREREQUISITES_READY", "reason_codes": [],
        "authorized_operations": [], "native_prerequisites": _inventory(nft="verified"),
        "package": {"name": "nftables"},
    }
    observations = iter((before, after))
    calls = []
    monkeypatch.setattr(prerequisites.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(prerequisites, "status", lambda: dict(next(observations)))
    monkeypatch.setattr(prerequisites, "_simulate", lambda: {
        "packages": ["libnftnl11", "libnftables1", "nftables"],
        "counts": {"upgraded": 0, "newly_installed": 3, "removed": 0},
    })

    def install_transaction(args, *, privileged, timeout=120):
        calls.append((args, privileged, timeout))
        return type("Result", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr(prerequisites, "_run_apt", install_transaction)
    result = prerequisites.install()
    assert result["status"] == "OS_PREREQUISITES_READY"
    assert result["installation"] == "installed"
    assert calls == [(prerequisites.INSTALL_ARGS, True, 600)]
    assert result["authorized_operations"][0]["argv"][0:3] == ["/usr/bin/sudo", "-n", "--"]


def test_taskfile_wires_one_time_setup_and_routine_qualification():
    taskfile = (ROOT / "Taskfile.yml").read_text(encoding="utf-8")
    assert "lite:dev:qualification:setup:os" in taskfile
    assert "qualification_os_prerequisites.py install" in taskfile
    assert "lite:dev:storage:p5:r01:live:qualify" in taskfile
    source = (ROOT / "scripts/dev/lite/run-r01-live-qualification.py").read_text(encoding="utf-8")
    assert "_require_os_prerequisites" in source
