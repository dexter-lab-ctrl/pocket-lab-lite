"""No processes, sockets or SSH. Exercise the real lease and state ownership paths."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import security_assurance_runtime_tunnel as tunnel

RUN = "a" * 64


class Child:
    pid = 100
    stopped = False

    def poll(self):
        return 0 if self.stopped else None

    def terminate(self):
        self.stopped = True

    def wait(self, timeout):
        assert self.stopped and timeout <= 3


@pytest.fixture
def transport(tmp_path, monkeypatch):
    marker = tmp_path / "private" / "runtime-tunnel.json"
    facts = dict(ssh_alias=tunnel.SSH_ALIAS, ssh_user="fixture", ssh_server_port=8022,
                 server_phone_ip="192.168.10.1", tailscale_ipv4="100.64.0.2", caddy_sni="fixture.invalid")
    child = Child()
    monkeypatch.setattr(tunnel, "STATE_FILE", marker)
    monkeypatch.setattr(tunnel, "discover_runtime_facts", lambda: (facts, {}))
    monkeypatch.setattr(tunnel, "_approved_sni", lambda: facts["caddy_sni"])
    monkeypatch.setattr(tunnel, "_port_open", lambda port: False)
    monkeypatch.setattr(tunnel, "_owns_listeners", lambda process, ports: process.poll() is None)
    monkeypatch.setattr(tunnel, "_tls_ready", lambda sni: True)
    monkeypatch.setattr(tunnel, "_api_ready", lambda: True)
    monkeypatch.setattr(tunnel, "_caddy_http_ready", lambda: True)
    monkeypatch.setattr(tunnel.time, "sleep", lambda delay: None)
    calls = []

    def spawn(argv, **kwargs):
        assert kwargs["shell"] is False and argv[-1] == tunnel.SSH_ALIAS
        assert {"StrictHostKeyChecking=yes", "IdentitiesOnly=yes", "BatchMode=yes",
                "ExitOnForwardFailure=yes", "ControlPath=none"} <= set(argv)
        calls.append(argv)
        return child
    monkeypatch.setattr(tunnel.subprocess, "Popen", spawn)
    return marker, child, calls


@pytest.mark.parametrize("route,count", [("application", 1), ("management", 1), ("combined", 5)])
def test_owned_minimum_and_exact_close(transport, route, count):
    marker, child, calls = transport
    with tunnel.fixed_runtime_tunnel(route=route, run_ref=RUN) as state:
        state.guard(RUN, route)
        summary = tunnel.sanitized_tunnel_summary(state)
        assert marker.exists() and calls[0].count("-L") == count
        assert "192.168." not in str(summary) and "fixture.invalid" not in str(summary)
        assert summary["lease_v1"]["cleanup"] == "PENDING"
        with pytest.raises(tunnel.RuntimeTunnelError, match="busy"):
            with tunnel.fixed_runtime_tunnel():
                pytest.fail()
    assert not marker.exists() and child.stopped and summary["lease_v1"]["cleanup"] == "CLOSED"


def test_no_foreign_adoption_or_unlink(transport, monkeypatch):
    marker, child, calls = transport
    monkeypatch.setattr(tunnel, "_port_open", lambda p: True)
    with pytest.raises(tunnel.RuntimeTunnelError, match="collision"):
        with tunnel.fixed_runtime_tunnel():
            pytest.fail()
    marker.write_text("foreign")
    with pytest.raises(tunnel.RuntimeTunnelError, match="recovery"):
        with tunnel.fixed_runtime_tunnel():
            pytest.fail()
    assert marker.read_text() == "foreign" and not calls and not child.stopped


@pytest.mark.parametrize("loss", ["expiry", "process", "name", "identity", "route", "run"])
def test_lost_lease_stops_before_next_use(transport, monkeypatch, loss):
    marker, child, _ = transport
    with tunnel.fixed_runtime_tunnel(run_ref=RUN) as state:
        if loss == "expiry":
            state.deadline = 0
        if loss == "process":
            child.stopped = True
        if loss == "identity":
            monkeypatch.setattr(tunnel, "_approved_sni", lambda: "changed.invalid")
        if loss == "name":
            marker.unlink()
            marker.write_text("other")
        with pytest.raises(tunnel.RuntimeTunnelError, match="lease_lost"):
            state.guard("b" * 64 if loss == "run" else RUN, "application" if loss == "route" else "combined")
    assert child.stopped and state.receipt["continuity"] == "LOST"
    if loss == "name":
        assert state.receipt["cleanup"] == "RECOVERY_REQUIRED" and marker.read_text() == "other"


def test_unready_child_and_interruption(transport, monkeypatch):
    marker, child, _ = transport
    clock = iter(range(100))
    monkeypatch.setattr(tunnel.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(tunnel, "_owns_listeners", lambda *args: False)
    with pytest.raises(tunnel.RuntimeTunnelError, match="readiness"):
        with tunnel.fixed_runtime_tunnel():
            pytest.fail()
    assert child.stopped and not marker.exists()


def test_ui_http_compatibility(transport, monkeypatch):
    marker, child, calls = transport
    monkeypatch.setattr(tunnel, "_tls_ready", lambda *_: pytest.fail("HTTP cannot prove TLS"))
    with pytest.raises(KeyboardInterrupt):
        with tunnel.ui_performance_runtime_tunnel() as state:
            assert state["transport"] == "ssh_loopback_caddy_http" and calls[0].count("-L") == 6
            raise KeyboardInterrupt
    assert child.stopped and not marker.exists()


def test_unknown_routes_never_select_a_fallback():
    with pytest.raises(tunnel.RuntimeTunnelError):
        tunnel.suite_route({"x": dict(suite_membership=["deep"], execution_lane="dev_pc_live_runtime",
                                     fixed_target="unknown")}, "deep")
    with pytest.raises(tunnel.RuntimeTunnelError):
        tunnel._ports("S1", False)


def test_advanced_transport_keeps_certificate_and_name_checks(monkeypatch):
    from unittest.mock import MagicMock

    connection = MagicMock()
    context = MagicMock()
    monkeypatch.setattr(tunnel.socket, "create_connection", connection)
    factory = MagicMock(return_value=context)
    monkeypatch.setattr(tunnel.ssl, "create_default_context", factory)
    context.wrap_socket.return_value.__enter__.return_value.version.return_value = "TLSv1.3"
    assert tunnel._tls_ready("fixture.invalid")
    connection.assert_called_once_with(("127.0.0.1", tunnel.CADDY_LOCAL_PORT), timeout=2.0)
    context.wrap_socket.assert_called_once_with(connection.return_value.__enter__.return_value,
                                                server_hostname="fixture.invalid")
    context.wrap_socket.side_effect = tunnel.ssl.SSLCertVerificationError("fixture")
    assert not tunnel._tls_ready("fixture.invalid")
    assert factory.call_count == 2
    assert "check_hostname" not in vars(context) and "verify_mode" not in vars(context)
