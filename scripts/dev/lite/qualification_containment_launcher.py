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
from pathlib import Path
import resource
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from dev_storage_r01_live_policy import load, require_complete_qli_policy
from qualification_egress import EgressError, require_effective, validate_url


MAX_FETCH = 512 * 1024 * 1024
MAX_ARGUMENTS = 64
ALLOWED_SCRIPTS = {
    "dev_storage_qualification_preflight.py",
    "dev_storage_case_runner.py",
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


def _limits(policy: dict) -> None:
    scope = policy.get("resource_scope") or {}
    max_file = int(scope.get("producer_max_file_bytes", MAX_FETCH))
    max_processes = int(scope.get("producer_max_processes", 128))
    max_seconds = int((policy.get("egress") or {}).get("total_seconds", 900))
    if not 1 <= max_file <= MAX_FETCH or not 1 <= max_processes <= 1024 or not 1 <= max_seconds <= 3600:
        _fail("QLI_LAUNCHER_RESOURCE_SCOPE_INVALID")
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (max_file, max_file))
        resource.setrlimit(resource.RLIMIT_NPROC, (max_processes, max_processes))
        resource.setrlimit(resource.RLIMIT_CPU, (max_seconds, max_seconds + 1))
    except (OSError, ValueError) as exc:
        raise LauncherError("QLI_LAUNCHER_RESOURCE_LIMIT_FAILED") from exc


def _environment(policy: dict) -> dict[str, str]:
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
    if "POCKETLAB_QLI_RUN_ID" in os.environ:
        environment["POCKETLAB_QLI_RUN_ID"] = os.environ["POCKETLAB_QLI_RUN_ID"]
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


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, msg, headers, newurl):
        raise LauncherError("QLI_LAUNCHER_REDIRECT_DENIED")


def _fetch(policy: dict, argv: list[str]) -> int:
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
    sys.stdout.buffer.write(content)
    sys.stdout.buffer.flush()
    return 0


def run(policy: dict, child: list[str]) -> int:
    require_complete_qli_policy(policy)
    if policy.get("production_access") is not False:
        _fail("QLI_PRODUCTION_ACCESS_DENIED")
    run_id = os.environ.get("POCKETLAB_QLI_RUN_ID")
    _no_new_privs()
    _limits(policy)
    if os.geteuid() == 0:
        _fail("QLI_LAUNCHER_ROOT_DENIED")
    require_effective(policy, run_id=run_id)
    if os.environ.get("POCKETLAB_QTC_CONTAINMENT_REQUIRED") == "1":
        import qualification_trust_capsule as qtc
        if not isinstance(run_id, str):
            _fail("QTC_RUN_ID_REQUIRED")
        qtc.require_run_containment(policy, run_id)
    if child[:1] == ["--fetch"]:
        return _fetch(policy, child)
    _fixed_child(policy, child)
    try:
        result = subprocess.run(child, cwd=Path(policy["checkout"]), env=_environment(policy),
                                stdin=subprocess.DEVNULL, check=False,
                                start_new_session=True,
                                timeout=int(policy["egress"]["total_seconds"]))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LauncherError("QLI_LAUNCHER_CHILD_FAILED") from exc
    return int(result.returncode)


def main(argv: list[str] | None = None) -> int:
    values = list(sys.argv[1:] if argv is None else argv)
    try:
        if len(values) < 4 or values[0] != "--policy-digest" or values[2] != "--":
            _fail("QLI_LAUNCHER_ARGUMENTS_INVALID")
        policy_digest = values[1]
        child = values[3:]
        policy, _ = load()
        if policy_digest != policy["egress"]["policy_digest"]:
            _fail("QLI_LAUNCHER_POLICY_DIGEST_INVALID")
        return run(policy, child)
    except (EgressError, LauncherError, OSError, ValueError, TypeError, KeyError) as exc:
        print(str(exc) or "QLI_LAUNCHER_BLOCKED", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
