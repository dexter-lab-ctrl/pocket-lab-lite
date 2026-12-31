#!/usr/bin/env python3
"""Create only fixed DEV-PC to Server Phone Runtime Security Assurance tunnels.

The caller cannot supply an SSH host, user, port, forward, URL, target, SNI, or
remote command. Discovery starts from the already managed pocketlab-termux SSH
alias. The connected phone reports the actual SSH server endpoint through
SSH_CONNECTION and its active Tailnet IPv4 through tailscale-cli/tailscale.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import secrets
import ipaddress
import json
import os
import re
import socket
import ssl
import stat
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Mapping

SSH = Path("/usr/bin/ssh")
SSH_ALIAS = "pocketlab-termux"
STATE_FILE = Path.home() / ".pocketlab-lite" / "qualification" / "runtime-tunnel.json"
SNI_FILE = Path.home() / ".pocketlab-lite" / "qualification" / "caddy-sni"
TAILNET = ipaddress.ip_network("100.64.0.0/10")
PRIVATE_V4 = tuple(ipaddress.ip_network(v) for v in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
TAILSCALE_DNS = re.compile(r"[a-z0-9-]+(?:\.[a-z0-9-]+)*\.ts\.net", re.I)
USER_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")
SNI_RE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,252}[A-Za-z0-9])?")
LOCAL_FORWARD_MAP = {
    14222: ("127.0.0.1", 4222),
    18080: ("127.0.0.1", 8080),
    18181: ("127.0.0.1", 8181),
    18222: ("127.0.0.1", 8222),
}
CADDY_LOCAL_PORT = 18443
CADDY_REMOTE_PORT = 443
CADDY_HTTP_LOCAL_PORT = 18444
CADDY_HTTP_REMOTE_PORT = 8443
UI_TUNNEL_READINESS_TIMEOUT_SECONDS = 30.0
UI_TUNNEL_READY_STREAK = 3
UI_TUNNEL_PROBE_INTERVAL_SECONDS = 0.25
API_HEALTH = "http://127.0.0.1:18080/health"
VERSION = "1.0.0"

REMOTE_DISCOVERY = r"""set -eu
case "${PREFIX:-}" in
  /data/data/com.termux/files/usr) ;;
  *) exit 73 ;;
esac
ts=""
if command -v tailscale-cli >/dev/null 2>&1; then
  ts="$(tailscale-cli ip -4 2>/dev/null | head -n 1 || true)"
elif command -v tailscale >/dev/null 2>&1; then
  ts="$(tailscale ip -4 2>/dev/null | head -n 1 || true)"
fi
printf 'TERMUX_OK=1\n'
printf 'SSH_CONNECTION=%s\n' "${SSH_CONNECTION:-}"
printf 'REMOTE_USER=%s\n' "$(id -un)"
printf 'TAILSCALE_IPV4=%s\n' "$ts"
"""


class RuntimeTunnelError(RuntimeError):
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _run(argv: list[str], *, timeout: int = 12) -> subprocess.CompletedProcess[str]:
    if not SSH.is_file():
        raise RuntimeTunnelError("runtime_ssh_client_unavailable")
    try:
        return subprocess.run(
            argv,
            check=False,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=max(1, timeout),
            env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()), "LC_ALL": "C", "LANG": "C"},
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeTunnelError("runtime_ssh_command_failed") from exc


def _safe_ssh_host(value: str) -> bool:
    candidate = str(value or "").strip().rstrip(".")
    if not candidate:
        return False
    try:
        address = ipaddress.ip_address(candidate)
    except ValueError:
        return bool(TAILSCALE_DNS.fullmatch(candidate))
    return isinstance(address, ipaddress.IPv4Address) and (
        address in TAILNET or any(address in network for network in PRIVATE_V4)
    )


def _ssh_config() -> dict[str, str]:
    result = _run([str(SSH), "-G", SSH_ALIAS], timeout=5)
    if result.returncode != 0:
        raise RuntimeTunnelError("runtime_ssh_alias_unavailable")
    config: dict[str, str] = {}
    for raw in result.stdout.splitlines():
        parts = raw.strip().split(None, 1)
        if len(parts) == 2 and parts[0].casefold() not in config:
            config[parts[0].casefold()] = parts[1].strip()
    if not _safe_ssh_host(config.get("hostname", "")):
        raise RuntimeTunnelError("runtime_ssh_alias_host_not_private")
    if not USER_RE.fullmatch(config.get("user", "")):
        raise RuntimeTunnelError("runtime_ssh_alias_user_invalid")
    port = config.get("port", "")
    if not port.isdigit() or not 1 <= int(port) <= 65535:
        raise RuntimeTunnelError("runtime_ssh_alias_port_invalid")
    required = {
        "batchmode": "yes",
        "passwordauthentication": "no",
        "kbdinteractiveauthentication": "no",
        "stricthostkeychecking": "yes",
        "identitiesonly": "yes",
    }
    strict_host_key = config.get("stricthostkeychecking", "").casefold()
    if any(
        config.get(key, "").casefold() != value
        for key, value in required.items()
        if key != "stricthostkeychecking"
    ) or strict_host_key not in {"yes", "true"}:
        raise RuntimeTunnelError("runtime_ssh_alias_policy_unsafe")
    known_hosts = config.get("userknownhostsfile", "")
    if not known_hosts or known_hosts.casefold() in {"/dev/null", "none"}:
        raise RuntimeTunnelError("runtime_ssh_alias_hostkey_store_invalid")
    if {"localforward", "remoteforward", "dynamicforward"}.intersection(config):
        raise RuntimeTunnelError("runtime_ssh_alias_forward_unsafe")
    return config


def _safe_server_ipv4(value: str) -> str:
    try:
        address = ipaddress.ip_address(str(value or "").strip())
    except ValueError as exc:
        raise RuntimeTunnelError("runtime_ssh_server_ip_invalid") from exc
    if not isinstance(address, ipaddress.IPv4Address):
        raise RuntimeTunnelError("runtime_ssh_server_ip_invalid")
    if address not in TAILNET and not any(address in network for network in PRIVATE_V4):
        raise RuntimeTunnelError("runtime_ssh_server_ip_not_private")
    return str(address)


def _tailnet_ipv4(value: str) -> str:
    try:
        address = ipaddress.ip_address(str(value or "").strip())
    except ValueError as exc:
        raise RuntimeTunnelError("runtime_tailscale_ipv4_invalid") from exc
    if not isinstance(address, ipaddress.IPv4Address) or address not in TAILNET:
        raise RuntimeTunnelError("runtime_tailscale_ipv4_invalid")
    return str(address)


def _approved_sni() -> str:
    try:
        details = SNI_FILE.lstat()
        if not stat.S_ISREG(details.st_mode) or stat.S_ISLNK(details.st_mode):
            raise RuntimeTunnelError("runtime_tls_identity_unavailable")
        if details.st_mode & 0o022:
            raise RuntimeTunnelError("runtime_tls_identity_permissions_unsafe")
        value = SNI_FILE.read_text(encoding="ascii").strip().casefold()
    except RuntimeTunnelError:
        raise
    except (OSError, UnicodeDecodeError) as exc:
        raise RuntimeTunnelError("runtime_tls_identity_unavailable") from exc
    if not SNI_RE.fullmatch(value) or "." not in value or ".." in value:
        raise RuntimeTunnelError("runtime_tls_identity_invalid")
    return value


def _parse_runtime_facts(output: str, config: Mapping[str, str], *, caddy_sni: str) -> dict[str, Any]:
    rows: dict[str, str] = {}
    for line in str(output or "").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            rows[key.strip()] = value.strip()
    if rows.get("TERMUX_OK") != "1":
        raise RuntimeTunnelError("runtime_termux_identity_unverified")
    connection = rows.get("SSH_CONNECTION", "").split()
    if len(connection) != 4:
        raise RuntimeTunnelError("runtime_ssh_connection_unavailable")
    server_ip = _safe_server_ipv4(connection[2])
    server_port = connection[3]
    if not server_port.isdigit() or not 1 <= int(server_port) <= 65535:
        raise RuntimeTunnelError("runtime_ssh_server_port_invalid")
    remote_user = rows.get("REMOTE_USER", "")
    if not USER_RE.fullmatch(remote_user):
        raise RuntimeTunnelError("runtime_ssh_remote_user_invalid")
    if remote_user != config.get("user"):
        raise RuntimeTunnelError("runtime_ssh_user_mismatch")
    if int(server_port) != int(config.get("port", "0")):
        raise RuntimeTunnelError("runtime_ssh_port_mismatch")
    tailscale_ip = _tailnet_ipv4(rows.get("TAILSCALE_IPV4", ""))
    return {
        "schema_version": "1.0.0",
        "captured_at": _utc_now(),
        "ssh_alias": SSH_ALIAS,
        "server_phone_ip": server_ip,
        "ssh_server_port": int(server_port),
        "ssh_user": remote_user,
        "tailscale_ipv4": tailscale_ip,
        "caddy_sni": caddy_sni,
        "server_phone_ip_source": "SSH_CONNECTION",
        "tailscale_ipv4_source": "tailscale_runtime_ip4",
        "caddy_sni_source": "operator_approved_local_marker",
    }


def discover_runtime_facts() -> tuple[dict[str, Any], dict[str, str]]:
    config = _ssh_config()
    result = _run([
        str(SSH),
        "-o", "BatchMode=yes",
        "-o", "PasswordAuthentication=no",
        "-o", "KbdInteractiveAuthentication=no",
        "-o", "StrictHostKeyChecking=yes",
        "-o", "ConnectTimeout=8",
        "-o", "ConnectionAttempts=1",
        "-o", "ProxyCommand=none",
        "-o", "ProxyJump=none",
        "-o", "IdentitiesOnly=yes",
        "-o", "PreferredAuthentications=publickey",
        "-o", "PermitLocalCommand=no",
        "-o", "ControlMaster=no", "-o", "ControlPath=none",
        "-o", "ForwardAgent=no", "-o", "ForwardX11=no",
        "-o", "ForkAfterAuthentication=no",
        "-o", "ClearAllForwardings=yes",
        SSH_ALIAS,
        REMOTE_DISCOVERY,
    ])
    if result.returncode != 0:
        raise RuntimeTunnelError("runtime_fact_discovery_failed")
    return _parse_runtime_facts(result.stdout, config, caddy_sni=_approved_sni()), config


def build_tunnel_argv(
    facts: Mapping[str, Any],
    config: Mapping[str, str],
    *,
    include_caddy_http: bool = False,
    route: str = "combined",
) -> list[str]:
    server_ip = _safe_server_ipv4(str(facts.get("server_phone_ip") or ""))
    tailscale_ip = _tailnet_ipv4(str(facts.get("tailscale_ipv4") or ""))
    server_port = int(facts.get("ssh_server_port") or 0)
    remote_user = str(facts.get("ssh_user") or "")
    if not 1 <= server_port <= 65535 or not USER_RE.fullmatch(remote_user):
        raise RuntimeTunnelError("runtime_tunnel_facts_invalid")
    argv = [
        str(SSH), "-N",
        "-o", "BatchMode=yes",
        "-o", "PasswordAuthentication=no",
        "-o", "KbdInteractiveAuthentication=no",
        "-o", "StrictHostKeyChecking=yes",
        "-o", "ExitOnForwardFailure=yes",
        "-o", "ConnectTimeout=8",
        "-o", "ConnectionAttempts=1",
        "-o", "ProxyCommand=none",
        "-o", "ProxyJump=none",
        "-o", "IdentitiesOnly=yes",
        "-o", "PreferredAuthentications=publickey",
        "-o", "PermitLocalCommand=no",
        "-o", "ControlMaster=no", "-o", "ControlPath=none",
        "-o", "ForwardAgent=no", "-o", "ForwardX11=no",
        "-o", "ForkAfterAuthentication=no",
        "-o", f"Hostname={server_ip}",
        "-p", str(server_port),
        "-l", remote_user,
    ]
    ports = _ports(route, include_caddy_http)
    for local_port, (remote_host, remote_port) in LOCAL_FORWARD_MAP.items():
        if local_port not in ports:
            continue
        argv.extend(["-L", f"127.0.0.1:{local_port}:{remote_host}:{remote_port}"])
    if CADDY_LOCAL_PORT in ports:
        argv.extend(["-L", f"127.0.0.1:{CADDY_LOCAL_PORT}:{tailscale_ip}:{CADDY_REMOTE_PORT}"])
    if include_caddy_http:
        # The qualification candidate uses the Server Phone's loopback Caddy
        # listener.  This preserves the normal Caddy -> FastAPI route and
        # avoids trusting an expired public certificate on an otherwise
        # loopback-only SSH transport.  The listener remains unreachable from
        # the LAN because both ends of this forward are explicit loopbacks.
        argv.extend(["-L", f"127.0.0.1:{CADDY_HTTP_LOCAL_PORT}:127.0.0.1:{CADDY_HTTP_REMOTE_PORT}"])
    argv.append(SSH_ALIAS)
    return argv


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=0.4):
            return True
    except OSError:
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _api_ready() -> bool:
    request = urllib.request.Request(API_HEALTH, headers={"Accept": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=2.0) as response:
            return int(response.status) == 200
    except (OSError, urllib.error.URLError, urllib.error.HTTPError):
        return False


def _tls_ready(sni: str) -> bool:
    context = ssl.create_default_context()
    try:
        with socket.create_connection(("127.0.0.1", CADDY_LOCAL_PORT), timeout=2.0) as raw:
            with context.wrap_socket(raw, server_hostname=sni) as tls:
                return bool(tls.version())
    except (OSError, ssl.SSLError):
        return False


def _caddy_http_ready() -> bool:
    request = urllib.request.Request(
        f"http://127.0.0.1:{CADDY_HTTP_LOCAL_PORT}/health",
        headers={"Accept": "application/json", "Cache-Control": "no-cache"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=2.0) as response:
            return int(response.status) == 200
    except (OSError, urllib.error.URLError, urllib.error.HTTPError):
        return False


# Policy names only. These are subsets of the original fixed forwards.
APPLICATION = "application"
MANAGEMENT = "management"
COMBINED = "combined"
ROUTES = {
    "approved_server_phone_caddy_tls_tunnel": APPLICATION,
    "fixed_caddy_browser_runtime": APPLICATION,
    "approved_server_phone_api_tunnel": MANAGEMENT,
    "fixed_server_phone_runtime_tunnels": COMBINED,
    "approved_loopback_listener_set": COMBINED,
}


def suite_route(registry, suite):
    if suite not in {"standard", "deep", "adversarial"}:
        raise RuntimeTunnelError("runtime_suite_invalid")
    targets = {spec["fixed_target"] for spec in registry.values()
               if suite in spec["suite_membership"] and spec["execution_lane"] == "dev_pc_live_runtime"}
    if not targets or not targets <= ROUTES.keys():
        raise RuntimeTunnelError("runtime_route_unknown")
    kinds = {ROUTES[target] for target in targets}
    return next(iter(kinds)) if len(kinds) == 1 else COMBINED


def _ports(route, ui):
    if ui and route == COMBINED:
        return [*LOCAL_FORWARD_MAP, CADDY_LOCAL_PORT, CADDY_HTTP_LOCAL_PORT]
    if not ui:
        if route == APPLICATION:
            return [CADDY_LOCAL_PORT]
        if route == MANAGEMENT:
            return [18080]
        if route == COMBINED:
            return [*LOCAL_FORWARD_MAP, CADDY_LOCAL_PORT]
    raise RuntimeTunnelError("runtime_route_unknown")


def _private(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _endpoint(facts):
    return _private([facts[key] for key in ("ssh_alias", "server_phone_ip", "ssh_server_port",
                                          "ssh_user", "tailscale_ipv4", "caddy_sni")])


@contextlib.contextmanager
def _exclusive():
    """Single private namespace shared by UI, manual hold and suite processes."""
    import fcntl
    folder = STATE_FILE.parent
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if folder.resolve() != folder:
        raise RuntimeTunnelError("runtime_state_unsafe")
    fd = os.open(folder, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
    try:
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise RuntimeTunnelError("runtime_state_unsafe")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeTunnelError("runtime_lease_busy") from None
        if os.path.lexists(STATE_FILE):
            raise RuntimeTunnelError("runtime_state_recovery_required")
        yield fd
    finally:
        os.close(fd)


def _publish(directory, payload):
    name = "." + secrets.token_hex(16)
    raw = (json.dumps(payload, sort_keys=True) + "\n").encode()
    fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    try:
        if os.write(fd, raw) != len(raw):
            raise RuntimeTunnelError("runtime_state_short_write")
        os.fsync(fd)
        identity = os.fstat(fd)
        # No replacement even when an older consumer doesn't take the lock.
        os.link(name, STATE_FILE.name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
    finally:
        os.close(fd)
        os.unlink(name, dir_fd=directory)
    os.fsync(directory)
    return identity, raw


def _same(directory, marker):
    identity, raw = marker
    try:
        fd = os.open(STATE_FILE.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            st = os.fstat(fd)
            return (os.path.samestat(identity, st) and st.st_nlink == 1 and not st.st_mode & 0o077
                    and stream.read(len(raw) + 1) == raw
                    and os.path.samestat(os.fstat(directory), STATE_FILE.parent.lstat()))
    except OSError:
        return False


def _owns_listeners(process, ports):
    """Match only fixed loopback listeners to the unreaped SSH child's socket inodes."""
    if process.poll() is not None:
        return False
    try:
        base = Path("/proc") / str(process.pid)
        owned = set()
        for index, entry in enumerate((base / "fd").iterdir()):
            if index >= 512:
                return False
            try:
                owned.add(os.readlink(entry))
            except FileNotFoundError:
                continue
        wanted = {f"0100007F:{p:04X}" for p in ports}
        with (base / "net/tcp").open(encoding="ascii") as stream:
            next(stream, None)
            for index, line in enumerate(stream):
                if index >= 16384:
                    return False
                columns = line.split()
                if columns[3] == "0A" and columns[1] in wanted:
                    if f"socket:[{columns[9]}]" not in owned:
                        return False
                    wanted.remove(columns[1])
        return not wanted and process.poll() is None
    except (OSError, ValueError, IndexError):
        return False


def _ready(process, ports, facts, ui):
    return (_owns_listeners(process, ports)
            and (18080 not in ports or _api_ready())
            and (_caddy_http_ready() if ui else CADDY_LOCAL_PORT not in ports or _tls_ready(facts["caddy_sni"]))
            and _owns_listeners(process, ports))


def _stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)
    return process.poll() is not None


def sanitized_tunnel_summary(state: Mapping[str, Any]) -> dict[str, Any]:
    result = {
        "status": "READY" if state.get("created_by_harness") else "DISCOVERED",
        "source": "managed_termux_runtime_discovery",
        "server_phone_ip_source": "SSH_CONNECTION",
        "tailscale_ipv4_source": "tailscale_runtime_ip4",
        "caddy_sni_source": "operator_approved_local_marker",
        "runtime_addresses_available": bool(state.get("server_phone_ip") and state.get("tailscale_ipv4")),
        "caddy_sni_approved": bool(state.get("caddy_sni")),
        "forward_count": len(state.get("local_forward_ports", [])),
        "created_by_harness": bool(state.get("created_by_harness")),
        "raw_addresses_persisted_in_assurance_evidence": False,
        "sanitized": True,
    }
    if isinstance(state, _Owned):
        result["lease_v1"] = state.receipt
    return result


class _Owned(dict):
    """Only this in-process context holds the child handle. State on disk is never adopted."""
    def __init__(self, payload, process, directory, marker, deadline, receipt):
        super().__init__(payload)
        self.process, self.directory, self.marker = process, directory, marker
        self.deadline, self.receipt = deadline, receipt
        self.target = _endpoint(payload)
        self.ports = tuple(payload["local_forward_ports"])

    def guard(self, run_ref, route, *, remaining=0):
        if (self.receipt["run"] != run_ref or self.receipt["route"] != route
                or self.receipt["continuity"] != "OBSERVED" or self.receipt["cleanup"] != "PENDING" or not _same(self.directory, self.marker)
                or self.target != _endpoint(self) or self["caddy_sni"] != _approved_sni()
                or time.monotonic() + remaining >= self.deadline
                or not _ready(self.process, self.ports, self, self.receipt["http"])
                or time.monotonic() + remaining >= self.deadline):
            self.receipt["continuity"] = "LOST"
            raise RuntimeTunnelError("runtime_lease_lost")


@contextlib.contextmanager
def _managed(*, route, run_ref, seconds, ui=False):
    if (not re.fullmatch("[0-9a-f]{64}", run_ref) or type(seconds) is not int
            or not 1 <= seconds <= 7200):
        raise RuntimeTunnelError("runtime_lease_invalid")
    ports = _ports(route, ui)
    with _exclusive() as directory:
        if any(_port_open(p) for p in ports):
            raise RuntimeTunnelError("runtime_ui_tunnel_port_collision" if ui else "runtime_fixed_port_collision")
        facts, config = discover_runtime_facts()
        lease = secrets.token_hex(16)
        receipt = dict(version=1, run=run_ref, route=route, lease=_private([lease, run_ref, _endpoint(facts)]),
                       seconds=seconds, http=ui, continuity="OBSERVED", cleanup="PENDING")
        marker = None
        child = subprocess.Popen(
            build_tunnel_argv(facts, config, include_caddy_http=ui, route=route),
            shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()),
                                        "LC_ALL": "C", "LANG": "C"})
        try:
            deadline = time.monotonic() + seconds
            wait_until = min(deadline, time.monotonic() + (UI_TUNNEL_READINESS_TIMEOUT_SECONDS if ui else 10))
            streak = 0
            while time.monotonic() < wait_until:
                if child.poll() is not None:
                    raise RuntimeTunnelError("runtime_tunnel_exited_early")
                streak = streak + 1 if _ready(child, ports, facts, ui) else 0
                if streak >= (UI_TUNNEL_READY_STREAK if ui else 1) and time.monotonic() < wait_until:
                    break
                time.sleep(UI_TUNNEL_PROBE_INTERVAL_SECONDS if ui else 0.15)
            else:
                raise RuntimeTunnelError("runtime_tunnel_readiness_failed")
            payload = dict(facts, created_by_harness=True, active=True, ssh_pid=child.pid,
                           local_forward_ports=ports, lease_id=lease, run_ref=run_ref)
            if ui:
                payload.update(transport="ssh_loopback_caddy_http", caddy_http_local_port=CADDY_HTTP_LOCAL_PORT)
            marker = _publish(directory, payload)
            state = _Owned(payload, child, directory, marker, deadline, receipt)
            yield state
        except BaseException:
            receipt["continuity"] = "LOST"
            raise
        finally:
            receipt["cleanup"] = "RECOVERY_REQUIRED"
            if child.poll() is not None or time.monotonic() >= deadline:
                receipt["continuity"] = "LOST"
            stopped = _stop(child)
            if marker is not None:
                if stopped and _same(directory, marker) and not any(_port_open(p) for p in ports):
                    os.unlink(STATE_FILE.name, dir_fd=directory)
                    os.fsync(directory)
                    receipt["cleanup"] = "CLOSED"
                elif ui or run_ref == _private("manual"):
                    raise RuntimeTunnelError("runtime_state_recovery_required")


def fixed_runtime_tunnel(*, route=COMBINED, run_ref=None, seconds=7200):
    return _managed(route=route, run_ref=_private("manual") if run_ref is None else run_ref, seconds=seconds)


def ui_performance_runtime_tunnel():
    # Preserve the existing explicit HTTP candidate lane and readiness streak.
    return _managed(route=COMBINED, run_ref=_private("ui"), seconds=7200, ui=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="store_true")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("check")
    sub.add_parser("hold")
    args = parser.parse_args(argv)
    if args.version:
        print(f"pocketlab-security-assurance-runtime-tunnel {VERSION}")
        return 0
    if args.command == "check":
        facts, _ = discover_runtime_facts()
        print(json.dumps({"status": "READY", **sanitized_tunnel_summary(facts)}, sort_keys=True))
        return 0
    if args.command == "hold":
        try:
            with fixed_runtime_tunnel() as state:
                print(json.dumps(sanitized_tunnel_summary(state), sort_keys=True), flush=True)
                while True:
                    state.guard(_private("manual"), COMBINED, remaining=30)
                    time.sleep(30)
        except KeyboardInterrupt:
            return 0
    parser.error("a fixed command is required")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
