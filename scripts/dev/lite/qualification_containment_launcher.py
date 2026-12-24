#!/usr/bin/env python3
"""Protected QL-I producer launcher.

The launcher is an unprivileged execution boundary installed only from an
independently approved QTC bundle.  Host administration owns the network
namespace, delegated cgroup and destination firewall; this process verifies
those pins, removes inherited proxy/secret state, applies bounded process
limits and admits only the fixed producer/fetch shapes used by QL-I.  It is
not a privileged command broker, keeps production access False and never
accepts a shell, executable path or policy path from a caller.
"""
from __future__ import annotations

import os
import base64
import io
import json
from pathlib import Path
import pwd
import re
import resource
import socket
import stat
import struct
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
from qualification_egress import EgressError, require_effective, validate_url
from qualification_trust_capsule import CONTAINMENT_PROBE_ID


MAX_FETCH = 512 * 1024 * 1024
MAX_ARGUMENTS = 64
MAX_MESSAGE = 512 * 1024
MAX_SERVER_DIAGNOSTIC = 16 * 1024
LAUNCHER_PROTOCOL = "pocketlab-lite.qtc-containment-launcher/v1"
LAUNCHER_SOCKET_PATH = Path("/run/pocketlab-qualification/containment-launcher.sock")
ALLOWED_SCRIPTS = {
    "dev_storage_qualification_preflight.py",
    "dev_storage_case_runner.py",
    "dev_storage_p5_qualification_runner.py",
}
ALLOWED_MODULES = {"pip", "venv"}


class LauncherError(ValueError):
    pass


def _fail(code: str) -> None:
    raise LauncherError(code)


def _no_new_privs() -> None:
    """Set the irreversible Linux no-new-privileges bit before admission."""
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.prctl(38, 1, 0, 0, 0) != 0:
            _fail("QLI_LAUNCHER_NO_NEW_PRIVS_FAILED")
    except (AttributeError, OSError, TypeError) as exc:
        raise LauncherError("QLI_LAUNCHER_NO_NEW_PRIVS_UNAVAILABLE") from exc


def _uid_thread_count(uid: int) -> int:
    """Return the current real-UID task count used by RLIMIT_NPROC.

    Linux applies RLIMIT_NPROC to the real UID across threads, while the
    signed cgroup pids.max is the workload-specific process boundary.  Count
    the existing UID tasks before adding the supplementary per-workload
    headroom so the launcher never lowers a global limit below its own
    already-running thread count.
    """
    total = 0
    try:
        entries = os.scandir("/proc")
    except OSError as exc:
        raise LauncherError("QLI_LAUNCHER_RESOURCE_LIMIT_FAILED") from exc
    with entries:
        for entry in entries:
            if not entry.name.isdecimal():
                continue
            try:
                real_uid = None
                threads = None
                with open(f"/proc/{entry.name}/status", "r", encoding="ascii") as status:
                    for line in status:
                        if line.startswith("Uid:"):
                            real_uid = int(line.split()[1])
                        elif line.startswith("Threads:"):
                            threads = int(line.split()[1])
                        if real_uid is not None and threads is not None:
                            break
                if real_uid == uid:
                    total += max(threads or 1, 1)
            except FileNotFoundError:
                # A process can exit between scandir and opening status.
                continue
            except (OSError, UnicodeError, ValueError, IndexError) as exc:
                raise LauncherError("QLI_LAUNCHER_RESOURCE_LIMIT_FAILED") from exc
    if total < 1:
        raise LauncherError("QLI_LAUNCHER_RESOURCE_LIMIT_FAILED")
    return total


def _nproc_limit(max_processes: int) -> int:
    """Keep RLIMIT_NPROC above existing UID tasks; cgroup pids.max is exact.

    The root-owned containment probe retains its exact signed readback value.
    The executor path gets one workload allowance above the current UID-wide
    task count, preventing unrelated developer threads from consuming the
    launcher's global limit.
    """
    if os.geteuid() == 0:
        return max_processes
    current = _uid_thread_count(os.getuid())
    _soft, hard = resource.getrlimit(resource.RLIMIT_NPROC)
    desired = current + max_processes
    if hard != resource.RLIM_INFINITY and desired > hard:
        raise LauncherError("QLI_LAUNCHER_RESOURCE_LIMIT_FAILED")
    return desired


def _limits(policy: dict) -> None:
    scope = policy.get("resource_scope") or {}
    max_file = int(scope.get("producer_max_file_bytes", MAX_FETCH))
    max_processes = int(scope.get("producer_max_processes", 128))
    max_seconds = int((policy.get("egress") or {}).get("total_seconds", 900))
    if not 1 <= max_file <= MAX_FETCH or not 1 <= max_processes <= 1024 or not 1 <= max_seconds <= 3600:
        _fail("QLI_LAUNCHER_RESOURCE_SCOPE_INVALID")
    try:
        nproc_limit = _nproc_limit(max_processes)
        resource.setrlimit(resource.RLIMIT_FSIZE, (max_file, max_file))
        resource.setrlimit(resource.RLIMIT_NPROC, (nproc_limit, nproc_limit))
        resource.setrlimit(resource.RLIMIT_CPU, (max_seconds, max_seconds + 1))
    except (OSError, ValueError, LauncherError) as exc:
        raise LauncherError("QLI_LAUNCHER_RESOURCE_LIMIT_FAILED") from exc


def _environment(policy: dict, run_id: str | None = None) -> dict[str, str]:
    egress = policy["egress"]
    allowed = {"LANG", "LC_ALL", "PATH", "PYTHONUNBUFFERED"}
    environment = {key: value for key, value in os.environ.items()
                   if key in allowed and "SECRET" not in key and not key.endswith("_TOKEN")}
    environment.update({
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": "/nonexistent",
        "PYTHONNOUSERSITE": "1",
        "PIP_CONFIG_FILE": os.devnull,
        "PIP_NO_INPUT": "1",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "HTTPS_PROXY": "",
        "HTTP_PROXY": "",
        "ALL_PROXY": "",
        "NO_PROXY": "*",
        "POCKETLAB_QLI_EGRESS_REQUIRED": "1",
        "POCKETLAB_QLI_EGRESS_POLICY_DIGEST": egress["policy_digest"],
        "POCKETLAB_QLI_EGRESS_LAUNCHER_SHA256": egress["launcher_sha256"],
    })
    if run_id is not None:
        environment["POCKETLAB_QLI_RUN_ID"] = run_id
    if os.environ.get("POCKETLAB_QTC_CONTAINMENT_REQUIRED") == "1":
        environment["POCKETLAB_QTC_CONTAINMENT_REQUIRED"] = "1"
    return environment


def _fixed_child(policy: dict, argv: list[str]) -> None:
    if not argv or len(argv) > MAX_ARGUMENTS or any(not isinstance(item, str) or not item for item in argv):
        _fail("QLI_LAUNCHER_CHILD_ARGUMENTS_INVALID")
    executable = Path(argv[0])
    if not executable.is_absolute() or executable.is_symlink() or not executable.is_file():
        _fail("QLI_LAUNCHER_EXECUTABLE_INVALID")
    checkout = Path(policy["checkout"]).resolve(strict=True)
    executable_info = executable.stat()
    if (executable_info.st_mode & 0o022
            or (executable_info.st_uid != 0
                and not executable.resolve(strict=True).is_relative_to(checkout))):
        _fail("QLI_LAUNCHER_EXECUTABLE_CUSTODY_INVALID")
    if len(argv) < 2:
        _fail("QLI_LAUNCHER_CHILD_SHAPE_INVALID")
    if argv[1] == "-m":
        if len(argv) < 3 or argv[2] not in ALLOWED_MODULES:
            _fail("QLI_LAUNCHER_MODULE_DENIED")
    else:
        script = Path(argv[1])
        if (not script.is_absolute() or script.is_symlink() or not script.is_file()
                or not script.resolve(strict=True).is_relative_to(checkout / "scripts" / "dev" / "lite")
                or script.name not in ALLOWED_SCRIPTS):
            _fail("QLI_LAUNCHER_SCRIPT_DENIED")


def _attach_to_delegated_cgroup(policy: dict) -> None:
    """Move this launcher into the one administrator-delegated cgroup.

    The launcher is unprivileged and accepts no cgroup path from its caller.
    Descendants inherit membership, so the fixed child and its pip/process
    tree remain inside the same resource boundary.
    """
    path = Path(policy.get("cgroup_parent", ""))
    if path != Path("/sys/fs/cgroup/pocketlab-qualification") or path.is_symlink() or not path.is_dir():
        _fail("QLI_LAUNCHER_CGROUP_SCOPE_INVALID")
    info = path.stat()
    try:
        executor_uid = int(policy["executor_uid"])
    except (KeyError, TypeError, ValueError):
        _fail("QLI_LAUNCHER_EXECUTOR_CUSTODY_INVALID")
    # cgroup v2 on the supported WSL host keeps cgroup.procs root-owned even
    # when the delegated directory is executor-owned.  Admit only the fixed
    # root launcher or the configured executor, and preserve the directory
    # owner binding in both cases.
    if (info.st_uid != executor_uid or os.geteuid() not in {0, executor_uid}
            or info.st_nlink < 2
            or not stat.S_ISDIR(info.st_mode)
            or stat.S_IMODE(info.st_mode) & 0o022):
        _fail("QLI_LAUNCHER_CGROUP_CUSTODY_INVALID")
    target = path / "cgroup.procs"
    if target.is_symlink() or not target.is_file():
        _fail("QLI_LAUNCHER_CGROUP_UNAVAILABLE")
    try:
        if str(os.getpid()) in target.read_text(encoding="ascii").split():
            return
        fd = os.open(target, os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            os.write(fd, str(os.getpid()).encode("ascii"))
        finally:
            os.close(fd)
        members = (path / "cgroup.procs").read_text(encoding="ascii").split()
    except (OSError, UnicodeError) as exc:
        raise LauncherError("QLI_LAUNCHER_CGROUP_ADMISSION_FAILED") from exc
    if str(os.getpid()) not in members:
        _fail("QLI_LAUNCHER_CGROUP_ADMISSION_UNCONFIRMED")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, msg, headers, newurl):
        raise LauncherError("QLI_LAUNCHER_REDIRECT_DENIED")


def _fetch(policy: dict, argv: list[str], *, output: io.BytesIO | None = None) -> int:
    if len(argv) != 4 or argv[0] != "--fetch" or argv[2] != "--max-bytes":
        _fail("QLI_LAUNCHER_FETCH_SHAPE_INVALID")
    url = argv[1]
    try:
        maximum = int(argv[3])
    except (TypeError, ValueError) as exc:
        raise LauncherError("QLI_LAUNCHER_RESPONSE_LIMIT_INVALID") from exc
    egress = policy["egress"]
    if maximum <= 0 or maximum > min(int(egress["max_response_bytes"]), MAX_FETCH):
        _fail("QLI_LAUNCHER_RESPONSE_LIMIT_INVALID")
    validate_url(policy, url)
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    request = Request(url, headers={"Accept": "application/octet-stream"}, method="GET")
    deadline = time.monotonic() + int(egress["total_seconds"])
    try:
        with opener.open(request, timeout=min(30, int(egress["total_seconds"]))) as response:
            content = bytearray()
            while True:
                if time.monotonic() >= deadline:
                    _fail("QLI_LAUNCHER_FETCH_DEADLINE")
                chunk = response.read(min(128 * 1024, maximum + 1 - len(content)))
                if not chunk:
                    break
                content.extend(chunk)
                if len(content) > maximum:
                    _fail("QLI_LAUNCHER_RESPONSE_LIMIT")
    except LauncherError:
        raise
    except (HTTPError, URLError, OSError, socket.timeout) as exc:
        raise LauncherError("QLI_LAUNCHER_FETCH_FAILED") from exc
    if output is None:
        sys.stdout.buffer.write(content)
        sys.stdout.buffer.flush()
    else:
        output.write(content)
    return 0


def _proc_namespace(pid: int) -> dict:
    try:
        info = os.stat(f"/proc/{pid}/ns/net")
    except OSError as exc:
        raise LauncherError("QTC_PROBE_PROCESS_NAMESPACE_UNAVAILABLE") from exc
    return {"device": info.st_dev, "inode": info.st_ino}


def _proc_in_cgroup(pid: int, cgroup: Path) -> bool:
    try:
        members = (cgroup / "cgroup.procs").read_text(encoding="ascii").split()
    except (OSError, UnicodeError) as exc:
        raise LauncherError("QTC_PROBE_CGROUP_READBACK_UNAVAILABLE") from exc
    return str(pid) in members


def _resource_scope_observed(containment: dict) -> bool:
    """Read back the fixed cgroup controls and compare them to the policy."""
    scope = containment["resource_scope"]
    expected = {
        "memory.max": str(scope["memory_bytes"]),
        "memory.swap.max": "0",
        "pids.max": str(scope["processes"]),
        "cpu.max": str(scope["cpu_max"]),
    }
    path = Path(containment["cgroup_parent"])
    try:
        observed = {
            name: (path / name).read_text(encoding="ascii").strip()
            for name in expected
        }
    except (OSError, UnicodeError) as exc:
        raise LauncherError("QTC_PROBE_RESOURCE_SCOPE_READBACK_UNAVAILABLE") from exc
    return observed == expected


def _descendant_probe(policy: dict, expected_namespace: dict) -> bool:
    """Inspect a fixed fork/descendant tree; callers cannot select code or args."""
    read_fd, write_fd = os.pipe()
    child = os.fork()
    if child == 0:
        os.close(read_fd)
        grandchild = os.fork()
        if grandchild == 0:
            time.sleep(0.2)
            os._exit(0)
        try:
            os.write(write_fd, str(grandchild).encode("ascii"))
            os.waitpid(grandchild, 0)
        finally:
            os.close(write_fd)
        os._exit(0)
    os.close(write_fd)
    try:
        raw = os.read(read_fd, 32)
        grandchild = int(raw.decode("ascii"))
        cgroup = Path(policy["cgroup_parent"])
        observed = (
            _proc_namespace(child) == expected_namespace
            and _proc_namespace(grandchild) == expected_namespace
            and _proc_in_cgroup(child, cgroup)
            and _proc_in_cgroup(grandchild, cgroup)
        )
    except (OSError, UnicodeError, ValueError) as exc:
        raise LauncherError("QTC_PROBE_DESCENDANT_READBACK_UNAVAILABLE") from exc
    finally:
        os.close(read_fd)
        try:
            os.waitpid(child, 0)
        except OSError as exc:
            raise LauncherError("QTC_PROBE_DESCENDANT_REAP_FAILED") from exc
    return observed


def _resolver_scope(policy: dict, host: str) -> bool:
    bindings = policy["egress"]["destination_bindings"]
    addresses = set()
    try:
        for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
            addresses.add(item[4][0])
    except OSError as exc:
        raise LauncherError("QTC_PROBE_DNS_FAILED") from exc
    if not addresses:
        raise LauncherError("QTC_PROBE_DNS_EMPTY")
    allowed = set(bindings["ipv4"]) | set(bindings["ipv6"])
    try:
        resolv = Path("/etc/resolv.conf").read_text(encoding="ascii")
    except (OSError, UnicodeError) as exc:
        raise LauncherError("QTC_PROBE_DNS_CONFIGURATION_UNAVAILABLE") from exc
    configured = {line.split()[1] for line in resolv.splitlines()
                  if len(line.split()) >= 2 and line.split()[0] == "nameserver"}
    return addresses <= allowed and configured <= set(bindings["dns_servers"])


def _network_probe(policy: dict) -> dict:
    """Run one fixed, policy-derived harmless probe without caller URLs."""
    egress = policy["egress"]
    allowed_addresses = set(egress["destination_bindings"]["ipv4"]) | set(
        egress["destination_bindings"]["ipv6"])
    host = None
    for candidate in sorted(egress["allowed_hosts"]):
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(
                candidate, 443, type=socket.SOCK_STREAM)}
        except OSError:
            continue
        if addresses and addresses <= allowed_addresses:
            host = candidate
            break
    if host is None:
        raise LauncherError("QTC_PROBE_APPROVED_DESTINATION_UNAVAILABLE")
    url = f"https://{host}/"
    validate_url(policy, url)
    # A successful fixed request proves that no redirect was followed.  If
    # the endpoint emits a redirect, the no-redirect handler below supplies
    # the stronger observed rejection evidence; both outcomes are contained.
    redirect_denied = True
    allowed_connectivity = False
    opener = build_opener(ProxyHandler({}), _NoRedirect())
    request = Request(url, headers={"Accept": "text/plain"}, method="HEAD")
    try:
        with opener.open(request, timeout=min(10, int(egress["total_seconds"]))) as response:
            response.read(1)
            allowed_connectivity = True
    except LauncherError as exc:
        if str(exc) != "QLI_LAUNCHER_REDIRECT_DENIED":
            raise
        # A redirect reaching the fixed handler is positive evidence that the
        # redirect policy, rather than a caller convention, stopped it.
        allowed_connectivity = True
        redirect_denied = True
    except HTTPError as exc:
        if 300 <= int(exc.code) < 400:
            allowed_connectivity = True
            redirect_denied = True
        elif 100 <= int(exc.code) < 600:
            # An HTTP response proves the approved destination was reached;
            # content and producer semantics are outside this probe.
            allowed_connectivity = True
        else:
            raise LauncherError("QTC_PROBE_CONNECTIVITY_FAILED") from exc
    except (URLError, OSError, socket.timeout) as exc:
        raise LauncherError("QTC_PROBE_CONNECTIVITY_FAILED") from exc
    try:
        validate_url(policy, "https://pocketlab-production.invalid/")
    except EgressError:
        destination_restricted = True
    else:
        destination_restricted = False
    environment = _environment(policy)
    host_isolated = (environment.get("HTTPS_PROXY") == ""
                     and environment.get("HTTP_PROXY") == ""
                     and environment.get("ALL_PROXY") == ""
                     and environment.get("HOME") == "/nonexistent"
                     and not any("SECRET" in key or key.endswith("_TOKEN")
                                 for key in environment))
    # These are intentionally separate evidence dimensions.  Resolver output,
    # URL validation and a sanitized environment describe application behavior;
    # they do not prove that the native namespace/firewall denied an
    # unapproved destination.  The privileged observer must supply that
    # readback before this probe can become a qualification PASS.
    evidence_dimensions = {
        "configured_policy": {
            "allowed_hosts_digest": p.digest(sorted(egress["allowed_hosts"])),
            "destination_bindings_digest": p.digest(egress["destination_bindings"]),
            "network_namespace": egress["network_namespace"],
            "production_access": policy.get("production_access"),
            "egress_policy_digest": egress.get("policy_digest"),
        },
        "application_behavior": {
            "approved_destination_reached": allowed_connectivity,
            "redirect_rejected": redirect_denied,
            "unapproved_destination_rejected": destination_restricted,
            "sanitized_environment": host_isolated,
        },
        "effective_native_enforcement": {
            "status": "not_observed",
            "reason": "native destination and DNS denial readback requires the independently administered observer",
            "destination_denial_observed": False,
            "dns_denial_observed": False,
            "production_route_denial_observed": False,
        },
    }
    return {
        "approved_connectivity": allowed_connectivity,
        "dns_contained": False,
        "redirects_contained": redirect_denied,
        "destination_restriction": False,
        "host_isolation": host_isolated,
        "production_isolation": False,
        "probe_host": host,
        "evidence_dimensions": evidence_dimensions,
    }


def _native_enforcement_observation(policy: dict, containment: dict) -> dict:
    """Use the fixed native owner; never derive native evidence from app output."""
    import qualification_containment_enforcement as enforcement
    egress = policy["egress"]
    return enforcement.observe_effective_denials(
        allowed_hosts=sorted(egress["allowed_hosts"]),
        expected_bindings=egress["destination_bindings"],
        expected_digest=containment.get("enforcement_config_sha256"),
    )


def behavioral_probe(policy: dict, run_id: str, *, containment: dict,
                     qtc_digest: str, qli_digest: str) -> dict:
    """Produce fixed launcher evidence before ordinary effective admission."""
    if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id):
        _fail("QTC_RUN_ID_REQUIRED")
    if policy.get("production_access") is not False:
        _fail("QLI_PRODUCTION_ACCESS_DENIED")
    import qualification_trust_capsule as qtc
    namespace = qtc._namespace_identity()
    egress = policy["egress"]
    if namespace != egress["network_namespace"] or namespace != containment["network_namespace"]:
        _fail("QTC_PROBE_NETWORK_NAMESPACE_CHANGED")
    probe_policy = dict(policy)
    probe_policy["cgroup_parent"] = containment["cgroup_parent"]
    if not _descendant_probe(probe_policy, containment["network_namespace"]):
        _fail("QTC_PROBE_DESCENDANTS_NOT_CONTAINED")
    limits = [resource.getrlimit(item) for item in
              (resource.RLIMIT_CPU, resource.RLIMIT_NPROC, resource.RLIMIT_FSIZE)]
    resource_observed = (_resource_scope_observed(containment)
                         and limits[0][0] > 0
                         and limits[0][0] != resource.RLIM_INFINITY
                         and limits[1][0] == int(containment["resource_scope"]["processes"])
                         and limits[2][0] > 0
                         and limits[2][0] != resource.RLIM_INFINITY)
    if not resource_observed:
        _fail("QTC_PROBE_RESOURCE_SCOPE_UNPROVED")
    network = _network_probe(policy)
    dimensions = network.get("evidence_dimensions")
    if not isinstance(dimensions, dict):
        _fail("QTC_PROBE_EVIDENCE_DIMENSIONS_INVALID")
    application = dimensions.get("application_behavior") if isinstance(dimensions, dict) else None
    if (not isinstance(application, dict)
            or not all(application.get(key) is True for key in (
                "approved_destination_reached", "redirect_rejected",
                "unapproved_destination_rejected", "sanitized_environment"))):
        _fail("QTC_PROBE_APPLICATION_CONTAINMENT_FAILED")
    return {
        "schema_version": LAUNCHER_PROTOCOL,
        "operation": "containment-probe",
        "status": "observed",
        "probe_id": CONTAINMENT_PROBE_ID,
        "run_id": run_id,
        "network_namespace": namespace,
        "cgroup_identity": qtc._cgroup_identity(Path(containment["cgroup_parent"])),
        "resource_scope_digest": containment["resource_scope_digest"],
        "qtc_policy_digest": qtc_digest,
        "qli_policy_digest": qli_digest,
        "child_processes_contained": True,
        "descendants_contained": True,
        **network,
        "resource_scope_observed": True,
        "sanitized": True,
    }


def run(policy: dict, child: list[str], *, run_id: str | None = None,
        require_qtc: bool = False, output: io.BytesIO | None = None) -> int:
    require_complete_qli_policy(policy)
    if policy.get("production_access") is not False:
        _fail("QLI_PRODUCTION_ACCESS_DENIED")
    run_id = run_id or os.environ.get("POCKETLAB_QLI_RUN_ID")
    _no_new_privs()
    _limits(policy)
    if os.geteuid() == 0:
        _fail("QLI_LAUNCHER_ROOT_DENIED")
    require_effective(policy, run_id=run_id)
    if require_qtc:
        import qualification_trust_capsule as qtc
        if not isinstance(run_id, str):
            _fail("QTC_RUN_ID_REQUIRED")
        qtc.require_run_containment(policy, run_id)
    _attach_to_delegated_cgroup(policy)
    if child[:1] == ["--fetch"]:
        return _fetch(policy, child, output=output)
    _fixed_child(policy, child)
    try:
        result = subprocess.run(child, cwd=Path(policy["checkout"]), env=_environment(policy, run_id),
                                stdin=subprocess.DEVNULL, check=False,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True,
                                timeout=int(policy["egress"]["total_seconds"]))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LauncherError("QLI_LAUNCHER_CHILD_FAILED") from exc
    return int(result.returncode)


def _receive(connection: socket.socket) -> dict:
    header = connection.recv(4)
    if len(header) != 4:
        _fail("QLI_LAUNCHER_PROTOCOL_INVALID")
    size = struct.unpack("!I", header)[0]
    if not 0 < size <= MAX_MESSAGE:
        _fail("QLI_LAUNCHER_MESSAGE_LIMIT")
    raw = bytearray()
    while len(raw) < size:
        chunk = connection.recv(size - len(raw))
        if not chunk:
            _fail("QLI_LAUNCHER_PROTOCOL_INVALID")
        raw.extend(chunk)
    value = p.decode(bytes(raw))
    if not isinstance(value, dict):
        _fail("QLI_LAUNCHER_REQUEST_INVALID")
    return value


def _send(connection: socket.socket, value: dict) -> None:
    raw = p.canonical(value)
    if len(raw) > MAX_MESSAGE:
        _fail("QLI_LAUNCHER_RESPONSE_LIMIT")
    connection.sendall(struct.pack("!I", len(raw)) + raw)


def _encoded(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decoded(value: object) -> bytes:
    if not isinstance(value, str) or len(value) > MAX_MESSAGE:
        _fail("QLI_LAUNCHER_RESPONSE_INVALID")
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except (TypeError, ValueError) as exc:
        raise LauncherError("QLI_LAUNCHER_RESPONSE_INVALID") from exc


def _client(policy: dict, policy_digest: str, child: list[str]) -> int:
    """Send one fixed child request to the namespace-owning systemd service."""
    qtc_required = os.environ.get("POCKETLAB_QTC_CONTAINMENT_REQUIRED") == "1"
    run_id = os.environ.get("POCKETLAB_QLI_RUN_ID", "")
    if qtc_required and not re.fullmatch(r"[a-f0-9]{32}", run_id):
        _fail("QTC_RUN_ID_REQUIRED")
    capture_stdout = child[:1] == ["--fetch"]
    maximum = 0
    if capture_stdout:
        if len(child) != 4 or child[2] != "--max-bytes":
            _fail("QLI_LAUNCHER_FETCH_SHAPE_INVALID")
        try:
            maximum = int(child[3])
        except (TypeError, ValueError) as exc:
            raise LauncherError("QLI_LAUNCHER_RESPONSE_LIMIT_INVALID") from exc
        if maximum <= 0 or maximum > min(int(policy["egress"]["max_response_bytes"]), MAX_FETCH):
            _fail("QLI_LAUNCHER_RESPONSE_LIMIT_INVALID")
    request = {
        "schema_version": LAUNCHER_PROTOCOL,
        "policy_digest": policy_digest,
        "run_id": run_id,
        "qtc_required": qtc_required,
        "child": child,
        "capture_stdout": capture_stdout,
        "max_stdout": maximum,
    }
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(10)
        connection.connect(str(LAUNCHER_SOCKET_PATH))
        _send(connection, request)
        response = _receive(connection)
    expected = {"schema_version", "status", "returncode", "stdout", "stderr", "sanitized"}
    if (set(response) != expected or response["schema_version"] != LAUNCHER_PROTOCOL
            or response["status"] not in {"completed", "blocked"}
            or type(response["returncode"]) is not int or response["sanitized"] is not True):
        _fail("QLI_LAUNCHER_RESPONSE_INVALID")
    stdout = _decoded(response["stdout"])
    stderr = _decoded(response["stderr"])
    if len(stdout) > maximum:
        _fail("QLI_LAUNCHER_RESPONSE_LIMIT")
    if stdout:
        sys.stdout.buffer.write(stdout)
        sys.stdout.buffer.flush()
    if stderr:
        sys.stderr.buffer.write(stderr[:MAX_SERVER_DIAGNOSTIC])
        sys.stderr.buffer.flush()
    return response["returncode"]


def request_behavioral_probe(qli_policy: dict, qli_digest: str,
                             qtc_policy: dict, qtc_digest: str,
                             run_id: str) -> dict:
    """Request only the fixed probe; no command, executable, URL or path input."""
    if not re.fullmatch(r"[a-f0-9]{32}", run_id):
        _fail("QTC_RUN_ID_REQUIRED")
    if p.digest(qli_policy) != qli_digest or p.digest(qtc_policy) != qtc_digest:
        _fail("QTC_PROBE_POLICY_BINDING_INVALID")
    request = {
        "schema_version": LAUNCHER_PROTOCOL,
        "operation": "containment-probe",
        "policy_digest": qtc_digest,
        "qli_policy_digest": qli_digest,
        "probe_id": CONTAINMENT_PROBE_ID,
        "run_id": run_id,
    }
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(15)
        connection.connect(str(LAUNCHER_SOCKET_PATH))
        _send(connection, request)
        response = _receive(connection)
    if (set(response) == {"schema_version", "status", "returncode", "stdout",
                          "stderr", "sanitized"}
            and response.get("schema_version") == LAUNCHER_PROTOCOL
            and response.get("status") == "blocked"
            and response.get("sanitized") is True):
        _fail("QTC_PROBE_EFFECTIVE_CONTAINMENT_FAILED")
    expected = {"schema_version", "operation", "status", "probe_id", "run_id",
                "network_namespace", "cgroup_identity", "resource_scope_digest",
                "qtc_policy_digest", "qli_policy_digest",
                "child_processes_contained", "descendants_contained",
                "approved_connectivity", "dns_contained", "redirects_contained",
                "destination_restriction", "host_isolation", "production_isolation",
                "probe_host", "evidence_dimensions", "resource_scope_observed", "sanitized"}
    if (set(response) != expected or response.get("schema_version") != LAUNCHER_PROTOCOL
            or response.get("operation") != "containment-probe"
            or response.get("status") not in {"observed", "blocked"}
            or response.get("probe_id") != CONTAINMENT_PROBE_ID
            or response.get("run_id") != run_id
            or response.get("qtc_policy_digest") != qtc_digest
            or response.get("qli_policy_digest") != qli_digest
            or response.get("sanitized") is not True):
        _fail("QTC_PROBE_RESPONSE_INVALID")
    if response["status"] != "observed":
        _fail("QTC_PROBE_EFFECTIVE_CONTAINMENT_FAILED")
    return response


def _drop_to_executor(uid: int) -> None:
    if os.geteuid() != 0 or type(uid) is not int or uid <= 0:
        _fail("QLI_LAUNCHER_EXECUTOR_CUSTODY_INVALID")
    try:
        account = pwd.getpwuid(uid)
        os.initgroups(account.pw_name, account.pw_gid)
        _clear_inheritable_capabilities()
        os.setgid(account.pw_gid)
        os.setuid(uid)
    except (KeyError, OSError) as exc:
        raise LauncherError("QLI_LAUNCHER_EXECUTOR_DROP_FAILED") from exc
    if os.geteuid() != uid:
        _fail("QLI_LAUNCHER_EXECUTOR_DROP_FAILED")


def _clear_inheritable_capabilities() -> None:
    """Drop ambient-derived inheritable capabilities before the UID change.

    The service needs CAP_SETUID briefly to perform the fixed root-to-executor
    transition.  Ambient capabilities also populate the inheritable set, and
    that set survives the UID change even after effective and permitted
    capabilities are cleared.  Clear only the inheritable set while the
    service still has the bounded root capability set; the post-drop
    ``require_effective`` check then observes a fully unprivileged child.
    """
    try:
        import ctypes

        class _CapHeader(ctypes.Structure):
            _fields_ = [("version", ctypes.c_uint32), ("pid", ctypes.c_int)]

        class _CapData(ctypes.Structure):
            _fields_ = [
                ("effective", ctypes.c_uint32),
                ("permitted", ctypes.c_uint32),
                ("inheritable", ctypes.c_uint32),
            ]

        header = _CapHeader(0x20080522, 0)
        data = (_CapData * 2)()
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.capget(ctypes.byref(header), ctypes.byref(data)) != 0:
            raise OSError(ctypes.get_errno(), "capget")
        data[0].inheritable = 0
        data[1].inheritable = 0
        if libc.capset(ctypes.byref(header), ctypes.byref(data)) != 0:
            raise OSError(ctypes.get_errno(), "capset")
    except (AttributeError, OSError, TypeError, ValueError) as exc:
        raise LauncherError("QLI_LAUNCHER_CAPABILITY_DROP_FAILED") from exc


def _serve_connection(connection: socket.socket, policy: dict) -> None:
    try:
        # The socket service may outlive a policy revision.  Reopen the
        # protected policy for every request so expiry/revocation cannot wait
        # for a service restart.
        policy, _ = load()
        require_complete_qli_policy(policy)
        _, peer_uid, _ = struct.unpack(
            "3i", connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
        request = _receive(connection)
        import qualification_trust_capsule as qtc
        qtc_policy, qtc_digest, checked = qtc.load_provisioning_policy(
            policy, p.digest(policy), Path(policy["checkout"]), allow_administrator=True)
        observer_uid = int(checked["services"]["containment_observer"]["uid"])
        if request.get("operation") == "containment-probe":
            expected = {"schema_version", "operation", "policy_digest", "qli_policy_digest",
                        "probe_id", "run_id"}
            if (peer_uid != observer_uid or set(request) != expected
                    or request["schema_version"] != LAUNCHER_PROTOCOL
                    or request["policy_digest"] != qtc_digest
                    or request["qli_policy_digest"] != p.digest(policy)
                    or request["probe_id"] != CONTAINMENT_PROBE_ID
                    or not re.fullmatch(r"[a-f0-9]{32}", request["run_id"])):
                _fail("QTC_PROBE_REQUEST_INVALID")
            # The fixed probe is an administrative observation, not candidate
            # code.  Keep this root-owned service for namespace/cgroup
            # readback; ordinary workload requests still drop to the executor.
            _attach_to_delegated_cgroup(policy)
            _no_new_privs()
            _limits(policy)
            qtc_resource_scope = {
                "memory_bytes": checked["resource_scope"]["memory_bytes"],
                "processes": checked["resource_scope"]["processes"],
                "cpu_max": checked["resource_scope"]["cpu_max"],
            }
            probe_containment = {
                **checked["containment"],
                "resource_scope": qtc_resource_scope,
            }
            _send(connection, behavioral_probe(
                policy, request["run_id"], containment=probe_containment,
                qtc_digest=qtc_digest, qli_digest=p.digest(policy)))
            return
        if peer_uid != int(policy["executor_uid"]):
            _fail("QLI_LAUNCHER_CALLER_DENIED")
        expected = {"schema_version", "policy_digest", "run_id", "qtc_required", "child",
                    "capture_stdout", "max_stdout"}
        if (set(request) != expected or request["schema_version"] != LAUNCHER_PROTOCOL
                or request["policy_digest"] != policy["egress"]["policy_digest"]
                or not isinstance(request["run_id"], str)
                or type(request["qtc_required"]) is not bool
                or not isinstance(request["child"], list)
                or type(request["capture_stdout"]) is not bool
                or type(request["max_stdout"]) is not int or request["max_stdout"] < 0
                or (request["qtc_required"]
                    and not re.fullmatch(r"[a-f0-9]{32}", request["run_id"]))
                or (not request["qtc_required"] and request["run_id"]
                    and not re.fullmatch(r"[a-f0-9]{32}", request["run_id"]))):
            _fail("QLI_LAUNCHER_REQUEST_INVALID")
        child = request["child"]
        capture_stdout = request["capture_stdout"]
        maximum = request["max_stdout"]
        if capture_stdout != (child[:1] == ["--fetch"]):
            _fail("QLI_LAUNCHER_REQUEST_INVALID")
        if maximum > min(int(policy["egress"]["max_response_bytes"]), MAX_FETCH):
            _fail("QLI_LAUNCHER_RESPONSE_LIMIT_INVALID")
        _fixed_child(policy, child)
        output = io.BytesIO() if capture_stdout else None
        _attach_to_delegated_cgroup(policy)
        _drop_to_executor(int(policy["executor_uid"]))
        returncode = run(policy, child, run_id=request["run_id"] or None,
                         require_qtc=request["qtc_required"], output=output)
        stdout = output.getvalue() if output is not None else b""
        _send(connection, {"schema_version": LAUNCHER_PROTOCOL, "status": "completed",
                           "returncode": returncode, "stdout": _encoded(stdout),
                           "stderr": "", "sanitized": True})
    except (EgressError, LauncherError, OSError, ValueError, TypeError, KeyError) as exc:
        diagnostic = (str(exc) or "QLI_LAUNCHER_BLOCKED").encode("ascii", "replace")
        _send(connection, {"schema_version": LAUNCHER_PROTOCOL, "status": "blocked",
                           "returncode": 2, "stdout": "", "stderr": _encoded(diagnostic[:MAX_SERVER_DIAGNOSTIC]),
                           "sanitized": True})


def serve() -> None:
    """Serve fixed child requests from systemd socket activation."""
    if os.geteuid() != 0:
        _fail("QLI_LAUNCHER_SERVICE_ROOT_REQUIRED")
    policy, _ = load()
    require_complete_qli_policy(policy)
    if os.environ.get("LISTEN_PID") != str(os.getpid()) or os.environ.get("LISTEN_FDS") != "1":
        _fail("QLI_LAUNCHER_SOCKET_ACTIVATION_REQUIRED")
    listener = socket.socket(fileno=3)
    try:
        while True:
            connection, _ = listener.accept()
            pid = os.fork()
            if pid == 0:
                listener.close()
                try:
                    connection.settimeout(15)
                    _serve_connection(connection, policy)
                finally:
                    connection.close()
                os._exit(0)
            connection.close()
            os.waitpid(pid, 0)
    finally:
        listener.close()


def main(argv: list[str] | None = None) -> int:
    values = list(sys.argv[1:] if argv is None else argv)
    try:
        if values[:1] == ["serve"] and len(values) == 1:
            serve()
            return 0
        if len(values) < 4 or values[0] != "--policy-digest" or values[2] != "--":
            _fail("QLI_LAUNCHER_ARGUMENTS_INVALID")
        policy_digest = values[1]
        child = values[3:]
        policy, _ = load()
        if policy_digest != policy["egress"]["policy_digest"]:
            _fail("QLI_LAUNCHER_POLICY_DIGEST_INVALID")
        return _client(policy, policy_digest, child)
    except (EgressError, LauncherError, OSError, ValueError, TypeError, KeyError) as exc:
        print(str(exc) or "QLI_LAUNCHER_BLOCKED", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
