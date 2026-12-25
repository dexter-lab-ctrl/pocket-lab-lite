#!/usr/bin/env python3
"""QL-I host-controlled egress and child-process boundary.

Application URL allowlists remain useful input validation, but they do not
control pip, DNS, redirects, or child processes.  The QL-I path therefore
requires an administrator-pinned launcher and a fresh independently owned
containment observation before it can start a live producer subprocess.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, require_private


MAX_OUTPUT = 128 * 1024
STDERR_CHUNK = 64 * 1024
HOST_RE = re.compile(r"^[a-z0-9.-]{1,253}$")
FORBIDDEN_ENV = {
    "GITHUB_TOKEN", "GH_TOKEN", "PYPI_TOKEN", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL",
    "HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "NO_PROXY", "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY", "POCKETLAB_HARNESS_PROVISIONING_TOKEN",
}


class EgressError(ValueError):
    pass


def _fail(code: str):
    raise EgressError(code)


def _hex(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        _fail("QLI_EGRESS_ATTESTATION_UNAVAILABLE")
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(128 * 1024):
            hasher.update(chunk)
    return hasher.hexdigest()


def _policy(policy: dict) -> dict:
    value = policy.get("egress") if isinstance(policy, dict) else None
    if not isinstance(value, dict):
        _fail("QLI_ADMINISTRATOR_EGRESS_REQUIRED")
    required = {"launcher", "launcher_sha256", "policy_digest", "network_namespace",
                "cgroup_identity", "allowed_hosts", "max_response_bytes", "max_retries",
                "total_seconds", "attestation_path", "attestation_sha256"}
    extended = required | {"destination_bindings"}
    run_bound = extended | {"attestation_mode"}
    if set(value) not in (required, extended, run_bound):
        _fail("QLI_EGRESS_POLICY_FIELDS_INVALID")
    if "destination_bindings" in value:
        bindings = value["destination_bindings"]
        if (not isinstance(bindings, dict)
                or set(bindings) != {"allowed_hosts", "ipv4", "ipv6", "dns_servers", "digest"}
                or bindings["allowed_hosts"] != sorted(value["allowed_hosts"])
                or not _hex(bindings["digest"])):
            _fail("QLI_EGRESS_BINDINGS_INVALID")
    if "attestation_mode" in value and value["attestation_mode"] != "qtc-run-bound-observer":
        _fail("QLI_EGRESS_ATTESTATION_MODE_INVALID")
    return value


def _current_namespace() -> dict:
    info = os.stat("/proc/self/ns/net")
    return {"device": info.st_dev, "inode": info.st_ino}


def _read_attestation(policy: dict, *, run_id: str | None = None) -> dict:
    egress = _policy(policy)
    path = Path(egress["attestation_path"])
    dynamic = egress.get("attestation_mode") == "qtc-run-bound-observer"
    if (not path.is_absolute() or ".." in path.parts or path.is_relative_to(Path("/mnt"))
            or path.is_relative_to(Path("/data"))
            or (not dynamic and _digest(path) != egress["attestation_sha256"])):
        _fail("QLI_EGRESS_ATTESTATION_CHANGED")
    try:
        with absolute_dir(path.parent) as parent:
            info = os.stat(path.name, dir_fd=parent, follow_symlinks=False)
            if info.st_uid == os.geteuid() or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022:
                _fail("QLI_EGRESS_ATTESTATION_CUSTODY_INVALID")
            raw = path.read_bytes()
        value = p.decode(raw)
    except (OSError, ValueError, TypeError) as exc:
        raise EgressError("QLI_EGRESS_ATTESTATION_INVALID") from exc
    if not isinstance(value, dict):
        _fail("QLI_EGRESS_ATTESTATION_INVALID")
    required = {"schema_version", "policy_digest", "network_namespace", "cgroup_identity",
                "launcher_sha256", "status", "observation_level", "child_processes_contained", "dns_contained",
                "redirects_contained", "observed_at", "run_id"}
    if set(value) != required or value["schema_version"] != "pocketlab-lite.qli-egress-attestation/v1":
        _fail("QLI_EGRESS_ATTESTATION_INVALID")
    if (value["policy_digest"] != egress["policy_digest"]
            or value["network_namespace"] != egress["network_namespace"]
            or value["cgroup_identity"] != egress["cgroup_identity"]
            or value["launcher_sha256"] != egress["launcher_sha256"]
            or value["status"] != "active"
            or value.get("observation_level") != "behaviorally_observed"
            or value["child_processes_contained"] is not True
            or value["dns_contained"] is not True
            or value["redirects_contained"] is not True):
        _fail("QLI_EGRESS_EFFECTIVE_CONTAINMENT_UNPROVED")
    if (not isinstance(value["run_id"], str)
            or not re.fullmatch(r"[a-f0-9]{32}", value["run_id"])
            or run_id is not None and value["run_id"] != run_id):
        _fail("QLI_EGRESS_RUN_BINDING_INVALID")
    if dynamic:
        try:
            import qualification_trust_capsule as qtc
            qtc_digest = p.digest(policy)
            qtc_policy, _, checked = qtc.load_provisioning_policy(
                policy, qtc_digest, Path(policy["checkout"]))
            qtc.verify_containment(qtc_policy, checked, qtc_digest, value["run_id"])
        except Exception as exc:
            if isinstance(exc, EgressError):
                raise
            raise EgressError("QLI_EGRESS_INDEPENDENT_OBSERVATION_INVALID") from exc
    try:
        observed_at = datetime.fromisoformat(value["observed_at"].replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise EgressError("QLI_EGRESS_ATTESTATION_TIMESTAMP_INVALID") from exc
    if observed_at.tzinfo is None or observed_at.utcoffset() is None:
        _fail("QLI_EGRESS_ATTESTATION_TIMESTAMP_INVALID")
    age = (datetime.now(timezone.utc) - observed_at.astimezone(timezone.utc)).total_seconds()
    freshness = min(int(egress["total_seconds"]), 900)
    if age < -5 or age > freshness:
        _fail("QLI_EGRESS_ATTESTATION_STALE")
    return value


def require_effective(policy: dict, *, run_id: str | None = None) -> dict:
    """Require host observation in addition to namespace and cgroup pins."""
    egress = _policy(policy)
    if _current_namespace() != egress["network_namespace"]:
        _fail("QLI_EGRESS_NETWORK_NAMESPACE_CHANGED")
    with open("/proc/self/status", "r", encoding="ascii") as stream:
        proc = dict(line.rstrip("\n").split(":\t", 1) for line in stream if ":\t" in line)
    if proc.get("NoNewPrivs") != "1" or any(not re.fullmatch(r"0+", proc.get(name, ""))
                                            for name in ("CapEff", "CapPrm", "CapInh", "CapAmb")):
        _fail("QLI_EGRESS_UNPRIVILEGED_REQUIRED")
    launcher = Path(egress["launcher"])
    if (launcher.is_symlink() or not launcher.is_file()
            or launcher.stat().st_uid == os.geteuid()
            or stat.S_IMODE(launcher.stat().st_mode) & 0o022
            or _digest(launcher) != egress["launcher_sha256"]):
        _fail("QLI_EGRESS_LAUNCHER_CHANGED")
    cgroup = Path(policy.get("cgroup_parent", ""))
    if not cgroup.is_absolute() or not cgroup.is_dir():
        _fail("QLI_EGRESS_CGROUP_UNAVAILABLE")
    import qualification_trust_capsule as qtc
    if qtc._cgroup_identity(cgroup) != egress["cgroup_identity"]:
        _fail("QLI_EGRESS_CGROUP_CHANGED")
    return _read_attestation(policy, run_id=run_id)


def validate_url(policy: dict, url: str) -> str:
    egress = _policy(policy)
    parsed = urlsplit(url)
    host = (parsed.hostname or "").casefold()
    try:
        port = parsed.port
    except ValueError:
        _fail("QLI_EGRESS_DESTINATION_DENIED")
    if (parsed.scheme != "https" or not HOST_RE.fullmatch(host)
            or parsed.username or parsed.password or port is not None
            or parsed.fragment or host not in set(egress["allowed_hosts"])):
        _fail("QLI_EGRESS_DESTINATION_DENIED")
    return host


def child_environment(policy: dict, base: dict[str, str] | None = None) -> dict[str, str]:
    egress = _policy(policy)
    env = {key: value for key, value in (base or os.environ).items()
           if key not in FORBIDDEN_ENV and not key.endswith("_TOKEN") and "SECRET" not in key}
    env.update({"HTTPS_PROXY": "", "HTTP_PROXY": "", "ALL_PROXY": "",
                "PIP_CONFIG_FILE": os.devnull, "PIP_NO_INPUT": "1",
                "POCKETLAB_QLI_EGRESS_REQUIRED": "1",
                "POCKETLAB_QLI_EGRESS_POLICY_DIGEST": egress["policy_digest"],
                "POCKETLAB_QLI_EGRESS_LAUNCHER_SHA256": egress["launcher_sha256"]})
    return env


def _kill_process_group(child: subprocess.Popen) -> None:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except OSError:
        pass
    try:
        child.wait(timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass


def _bounded_stderr(child: subprocess.Popen, deadline: float) -> bytes:
    """Drain child diagnostics without unbounded memory or disk growth."""
    stream = child.stderr
    if stream is None:
        return b""
    descriptor = stream.fileno()
    os.set_blocking(descriptor, False)
    selector = selectors.DefaultSelector()
    selector.register(descriptor, selectors.EVENT_READ)
    captured = bytearray()
    timed_out = False
    drain_deadline = None
    try:
        while selector.get_map():
            now = time.monotonic()
            if not timed_out and now >= deadline:
                timed_out = True
                _kill_process_group(child)
                drain_deadline = now + 5
            limit = drain_deadline if timed_out else deadline
            wait_for = max(0.0, min(0.25, limit - now))
            events = selector.select(wait_for)
            if not events:
                if timed_out and time.monotonic() >= drain_deadline:
                    break
                continue
            for key, _ in events:
                try:
                    chunk = os.read(key.fd, STDERR_CHUNK)
                except BlockingIOError:
                    continue
                if not chunk:
                    selector.unregister(key.fd)
                    continue
                if len(captured) < MAX_OUTPUT + 1:
                    captured.extend(chunk[:MAX_OUTPUT + 1 - len(captured)])
        if not timed_out:
            try:
                child.wait(timeout=max(0.0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired as exc:
                timed_out = True
                _kill_process_group(child)
                raise EgressError("QLI_EGRESS_DEADLINE_EXCEEDED") from exc
        if timed_out:
            raise EgressError("QLI_EGRESS_DEADLINE_EXCEEDED")
        return bytes(captured)
    finally:
        selector.close()
        stream.close()


def run_child(policy: dict, argv: list[str], *, cwd: Path, deadline: float,
              output: Path | None = None, base_env: dict[str, str] | None = None,
              run_id: str | None = None) -> dict:
    """Run a fixed producer child through the pinned host egress launcher."""
    if not isinstance(argv, list) or not argv or any(not isinstance(item, str) or not item for item in argv):
        _fail("QLI_EGRESS_CHILD_COMMAND_INVALID")
    effective_run_id = run_id or (base_env or os.environ).get("POCKETLAB_QLI_RUN_ID")
    qtc_required = (base_env or os.environ).get("POCKETLAB_QTC_CONTAINMENT_REQUIRED") == "1"
    # Reviewed bundle Python files are intentionally installed as 0644; the
    # fixed system interpreter must invoke the launcher rather than relying on
    # an executable bit that is not part of the bundle contract.
    import qualification_trust_capsule as qtc
    interpreter, _ = qtc._trusted_interpreter()
    qtc_observation = None
    if qtc_required:
        try:
            qtc_run_id = effective_run_id
            if not isinstance(qtc_run_id, str):
                _fail("QTC_RUN_ID_REQUIRED")
            # The protected systemd launcher performs the local namespace and
            # cgroup admission after it accepts this request.  The caller can
            # verify the signed run-bound record here without pretending that
            # its own developer namespace is the enforcement boundary.
            qtc_observation = qtc.require_run_containment(
                policy, qtc_run_id, require_local_identity=False)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
            if isinstance(exc, EgressError):
                raise
            raise EgressError("QTC_CONTAINMENT_UNPROVED") from exc
        observation = qtc_observation
    else:
        observation = require_effective(policy, run_id=effective_run_id)
    egress = _policy(policy)
    launcher = Path(egress["launcher"])
    command = [str(interpreter), "-B", str(launcher),
               "--policy-digest", egress["policy_digest"], "--", *argv]
    stream = None
    if output is not None:
        if output.is_symlink() or not output.parent.is_dir():
            _fail("QLI_EGRESS_OUTPUT_INVALID")
        descriptor = os.open(
            output,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        stream = os.fdopen(descriptor, "wb")
    else:
        stream = subprocess.DEVNULL
    try:
        child = subprocess.Popen(command, cwd=cwd, env=child_environment(policy, base_env),
                                 stdin=subprocess.DEVNULL, stdout=stream,
                                 stderr=subprocess.PIPE, start_new_session=True,
                                 close_fds=True)
    except BaseException:
        if output is not None and stream is not None:
            stream.close()
        raise
    try:
        stderr = _bounded_stderr(child, deadline)
    finally:
        if output is not None:
            stream.close()
    if child.returncode != 0:
        _fail("QLI_EGRESS_CHILD_FAILED")
    if len(stderr) > MAX_OUTPUT:
        _fail("QLI_EGRESS_OUTPUT_LIMIT")
    result = {"status": "completed", "returncode": child.returncode,
            "stderr_digest": hashlib.sha256(stderr or b"").hexdigest(),
            "containment_digest": p.digest(observation), "sanitized": True}
    if qtc_observation is not None:
        result["qtc_containment_digest"] = qtc_observation["observation_digest"]
        result["run_id"] = qtc_observation["run_id"]
    return result


def fetch(policy: dict, url: str, *, deadline: float, max_bytes: int,
          cwd: Path, run_id: str | None = None) -> bytes:
    """Fetch one approved URL through the host launcher, never through child
    library proxy or redirect defaults.

    The launcher owns DNS, TLS, redirect and namespace enforcement.  This
    source layer contributes destination validation and a bounded run-owned
    response readback only.
    """
    validate_url(policy, url)
    if type(max_bytes) is not int or not 0 < max_bytes <= _policy(policy)["max_response_bytes"]:
        _fail("QLI_EGRESS_RESPONSE_LIMIT_INVALID")
    with tempfile.TemporaryDirectory(prefix="pocketlab-qli-egress-") as temporary:
        output = Path(temporary) / "response.bin"
        run_child(policy, ["--fetch", url, "--max-bytes", str(max_bytes)],
                  cwd=cwd, deadline=deadline, output=output, run_id=run_id)
        try:
            raw = output.read_bytes()
        except OSError as exc:
            raise EgressError("QLI_EGRESS_RESPONSE_UNAVAILABLE") from exc
        if len(raw) > max_bytes:
            _fail("QLI_EGRESS_RESPONSE_LIMIT")
        return raw
