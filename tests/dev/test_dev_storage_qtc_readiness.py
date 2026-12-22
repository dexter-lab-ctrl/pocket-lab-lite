"""Bounded readiness fixtures; no systemd unit or protected service is started."""
from pathlib import Path
from types import SimpleNamespace
import os
import shutil
import socket
import sys
import tempfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import qualification_trust_capsule as qtc


def _socket_set(_tmp_path):
    tmp_path = Path(tempfile.mkdtemp(prefix="qtc-rdy-", dir="/tmp"))
    sockets = []
    values = {}
    uid = os.geteuid()
    for name in qtc.SERVICE_NAMES:
        directory = tmp_path / name
        directory.mkdir()
        path = directory / "service.sock"
        stream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        stream.bind(str(path))
        os.chmod(path, 0o660)
        sockets.append(stream)
        values[name] = {"socket": str(path), "uid": uid, "public_key": "a" * 64}
    launcher_dir = tmp_path / "launcher"
    launcher_dir.mkdir()
    launcher = launcher_dir / "containment-launcher.sock"
    launcher_stream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    launcher_stream.bind(str(launcher))
    os.chmod(launcher, 0o660)
    sockets.append(launcher_stream)
    return sockets, values, launcher, tmp_path


def test_readiness_requires_protocol_readback_and_accepts_socket_activation(tmp_path):
    sockets, services, launcher, root = _socket_set(tmp_path)
    try:
        policy = {"executor_uid": os.geteuid(), "checkout": str(tmp_path)}
        protocol_policy = {"checkout": str(tmp_path / "protocol-checkout")}
        checked = {"services": services, "administrator": {"uid": os.geteuid()}}
        calls = []

        def runner(command, **_kwargs):
            if command[-1] == qtc.AUXILIARY_UNITS[0]:
                return SimpleNamespace(returncode=1, stdout="inactive\n")
            if command[-1] == qtc.AUXILIARY_UNITS[1]:
                return SimpleNamespace(returncode=0, stdout="active\n")
            return SimpleNamespace(returncode=0, stdout="active\n")

        def protocol(policy_value, checked_value):
            calls.append((policy_value, checked_value))
            return {"status": "READY", "policy_agreement": True,
                    "key_pin_agreement": True, "ledger_accessibility": True}

        original = qtc.CONTAINMENT_LAUNCHER_SOCKET
        qtc.CONTAINMENT_LAUNCHER_SOCKET = launcher
        try:
            result = qtc._service_readiness(policy, checked, runner=runner,
                                            protocol_policy=protocol_policy,
                                            protocol_observer=protocol)
        finally:
            qtc.CONTAINMENT_LAUNCHER_SOCKET = original
        assert result["status"] == "READY"
        assert result["units"][qtc.AUXILIARY_UNITS[0]] == "socket-activated"
        assert result["protocol"]["ledger_accessibility"] is True
        assert len(calls) == 1
        assert calls[0][0] == protocol_policy
    finally:
        for stream in sockets:
            stream.close()
        shutil.rmtree(root)


def test_default_protocol_observer_separates_qli_and_qtc_service_pins(
    monkeypatch, tmp_path
):
    """Exercise the default observer with real fixture Unix sockets.

    QL-I supplies the signer, runtime, C3 and credential pins.  The validated
    QTC readback supplies delegated-authority and administrator pins.  The
    observer must traverse that complete boundary without treating a missing
    QL-I-only key as a protocol failure.
    """
    sockets, services, launcher, root = _socket_set(tmp_path)
    try:
        policy = {
            "checkout": str(tmp_path),
            "authority": {
                "evidence_public_key": "a" * 64,
                "runtime_observer_public_key": "a" * 64,
            },
            "c3": {"public_key": "a" * 64},
            "credentials": {"reviewer_public_key": "a" * 64},
        }
        checked = {"services": services, "administrator": {"uid": os.geteuid()}}

        import qualification_anchor as anchor
        import qualification_credentials as credentials
        import qualification_independent_authority as authority

        monkeypatch.setattr(authority, "discover", lambda *_args: {"status": "READY"})
        monkeypatch.setattr(credentials, "discover", lambda *_args: {"status": "READY"})
        monkeypatch.setattr(anchor, "discover", lambda *_args: {"status": "READY"})
        monkeypatch.setattr(
            anchor, "read_transition_view",
            lambda *_args: {"status": "READY", "current": {"checkpoint": "fixture"},
                            "pending": None},
        )

        def runner(command, **_kwargs):
            if command[-1] == qtc.AUXILIARY_UNITS[0]:
                return SimpleNamespace(returncode=1, stdout="inactive\n")
            if command[-1] == qtc.AUXILIARY_UNITS[1]:
                return SimpleNamespace(returncode=0, stdout="active\n")
            return SimpleNamespace(returncode=0, stdout="active\n")

        original = qtc.CONTAINMENT_LAUNCHER_SOCKET
        qtc.CONTAINMENT_LAUNCHER_SOCKET = launcher
        try:
            result = qtc._service_readiness(
                policy, checked, runner=runner, protocol_policy=policy)
        finally:
            qtc.CONTAINMENT_LAUNCHER_SOCKET = original
        assert result["status"] == "READY"
        assert result["protocol"]["status"] == "READY"
        assert result["protocol"]["transition"]["checkpoint_status"] == "COMMITTED"
    finally:
        for stream in sockets:
            stream.close()
        shutil.rmtree(root)


def test_readiness_rejects_manager_only_or_unproved_protocol_state(tmp_path):
    sockets, services, launcher, root = _socket_set(tmp_path)
    try:
        policy = {"executor_uid": os.geteuid(), "checkout": str(tmp_path)}
        checked = {"services": services, "administrator": {"uid": os.geteuid()}}
        runner = lambda *_args, **_kwargs: SimpleNamespace(returncode=0, stdout="active\n")
        original = qtc.CONTAINMENT_LAUNCHER_SOCKET
        qtc.CONTAINMENT_LAUNCHER_SOCKET = launcher
        try:
            with pytest.raises(qtc.QTCError, match="QTC_SERVICE_PROTOCOL_READBACK_UNPROVED"):
                qtc._service_readiness(
                    policy, checked, runner=runner,
                    protocol_observer=lambda *_args: {
                        "status": "READY", "policy_agreement": True,
                        "key_pin_agreement": False, "ledger_accessibility": True,
                    })
        finally:
            qtc.CONTAINMENT_LAUNCHER_SOCKET = original
    finally:
        for stream in sockets:
            stream.close()
        shutil.rmtree(root)


def test_upgrade_restarts_fixed_services_to_activate_reviewed_source(monkeypatch):
    commands = []

    def runner(command, **_kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout="")

    monkeypatch.setattr(qtc.subprocess, "run", runner)
    monkeypatch.setattr(
        qtc, "_service_readiness",
        lambda *_args, **_kwargs: {"status": "READY"},
    )
    monkeypatch.setattr(
        qtc, "_prepare_service_endpoint_for_start",
        lambda *args, **_kwargs: commands.append(("prepare", args[0])) or "absent",
    )
    effects = qtc._start_services(
        {"allowed_actions": ["enable_approved_services"]},
        {"administrator": {"uid": os.geteuid()}},
        {},
        restart_existing=True,
    )

    restart_commands = [command for command in commands
                        if len(command) >= 2 and command[:2] == ["systemctl", "restart"]]
    stop_commands = [command for command in commands
                     if isinstance(command, list) and len(command) >= 2
                     and command[:2] == ["systemctl", "stop"]]
    prepare_positions = [index for index, command in enumerate(commands)
                         if isinstance(command, tuple) and command[0] == "prepare"]
    stop_positions = [index for index, command in enumerate(commands)
                      if isinstance(command, list) and len(command) >= 2
                      and command[:2] == ["systemctl", "stop"]]
    restart_positions = [index for index, command in enumerate(commands)
                         if isinstance(command, list) and len(command) >= 2
                         and command[:2] == ["systemctl", "restart"]]
    assert stop_commands
    assert prepare_positions
    assert restart_positions
    assert max(stop_positions) < min(prepare_positions) < min(restart_positions)
    assert restart_commands
    assert all(command[1] != "start" for command in commands)
    assert "approved_services_restarted" in effects


def test_service_endpoint_parents_are_reconciled_for_executor_group(monkeypatch, tmp_path):
    actual_uid = os.geteuid()
    actual_gid = os.getegid()
    run_root = tmp_path / "run"
    run_root.mkdir(mode=0o755)
    endpoint_parent = run_root / "c3"
    endpoint_parent.mkdir(mode=0o750)
    monkeypatch.setattr(qtc.os, "geteuid", lambda: 0)
    monkeypatch.setattr(qtc.pwd, "getpwuid",
                        lambda _uid: SimpleNamespace(pw_gid=actual_gid))
    monkeypatch.setattr(qtc, "_directory",
                        lambda _path, **_kwargs: SimpleNamespace(
                            st_gid=0, st_mode=0o40750))
    assert qtc._reconcile_service_endpoint_parent(
        endpoint_parent, actual_uid, actual_gid) is True
    info = endpoint_parent.stat()
    assert info.st_gid == actual_gid
    assert os.stat(endpoint_parent).st_mode & 0o777 == 0o750


def test_producer_endpoint_parent_can_use_delegated_peer_group(monkeypatch, tmp_path):
    actual_uid = os.geteuid()
    executor_gid = os.getegid()
    delegated_gid = executor_gid + 1
    endpoint_parent = tmp_path / "producer-reviewer"
    endpoint_parent.mkdir(mode=0o750)
    monkeypatch.setattr(qtc.os, "geteuid", lambda: 0)
    monkeypatch.setattr(qtc, "_directory",
                        lambda _path, **_kwargs: SimpleNamespace(
                            st_gid=executor_gid, st_mode=0o40750))
    assert qtc._reconcile_service_endpoint_parent(
        endpoint_parent, actual_uid, executor_gid, delegated_gid) is True
    info = endpoint_parent.stat()
    assert info.st_gid == delegated_gid
    assert os.stat(endpoint_parent).st_mode & 0o777 == 0o750


def test_fixed_socket_cleanup_removes_only_provably_stale_endpoint(monkeypatch, tmp_path):
    run_root = tmp_path / "run"
    endpoint_parent = run_root / "c3"
    endpoint_parent.mkdir(mode=0o700, parents=True)
    endpoint = endpoint_parent / "c3.sock"
    stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stale.bind(str(endpoint))
    stale.close()
    os.chmod(endpoint, 0o660)
    monkeypatch.setattr(qtc, "RUN_ROOT", run_root)
    checked = {"services": {"c3": {"socket": str(endpoint), "uid": os.geteuid()}}}
    assert qtc._prepare_service_endpoint_for_start("c3", checked) == "stale_removed"
    assert not endpoint.exists()

    live = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    live.bind(str(endpoint))
    live.listen(1)
    os.chmod(endpoint, 0o660)
    try:
        assert qtc._prepare_service_endpoint_for_start("c3", checked) == "live"
        assert endpoint.exists()
    finally:
        live.close()


def test_fixed_socket_cleanup_rejects_unknown_endpoint_type(monkeypatch, tmp_path):
    run_root = tmp_path / "run"
    endpoint_parent = run_root / "c3"
    endpoint_parent.mkdir(mode=0o700, parents=True)
    endpoint = endpoint_parent / "c3.sock"
    endpoint.write_text("not a socket", encoding="ascii")
    os.chmod(endpoint, 0o660)
    monkeypatch.setattr(qtc, "RUN_ROOT", run_root)
    checked = {"services": {"c3": {"socket": str(endpoint), "uid": os.geteuid()}}}
    with pytest.raises(qtc.QTCError, match="QTC_SERVICE_ENDPOINT_CUSTODY_INVALID"):
        qtc._prepare_service_endpoint_for_start("c3", checked)
