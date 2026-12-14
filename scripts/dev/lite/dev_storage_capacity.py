"""Operation-specific resource observations, using existing P2 policy reserves."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import dev_storage_policy as p
import dev_storage_observation as observation_budget
from dev_storage_fs import identity


WINDOWS_INTEROP = "powershell.exe"
WINDOWS_TIMEOUT_SECONDS = 5
MAX_WINDOWS_OUTPUT = 64 * 1024
WINDOWS_VOLUME_SCHEMA = "pocketlab-lite.dev-storage-windows-volume/v1"
DISTRO_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,127}")
DIRECT_WINDOWS_PATH = re.compile(r"^/mnt/([A-Za-z])(?:/(.*))?$")


def platform_kind():
    release = platform.release().lower()
    return "wsl2" if "microsoft" in release or "wsl" in release else "linux" if platform.system() == "Linux" else "unsupported"


def observation(fd, at, scope):
    if fd is None:
        return None
    try:
        v = os.fstatvfs(fd)
        if v.f_frsize <= 0 or v.f_bavail < 0:
            return None
        inodes = v.f_files > 0 and 0 <= v.f_favail <= v.f_files
        return {"free_bytes": v.f_bavail * v.f_frsize, "observed_at": p.utc(at),
                "measurement_status": "current", "origin": "fstatvfs",
                "scope": scope, "confidence": "verified",
                "inode_total": v.f_files if inodes else None,
                "inode_free": v.f_favail if inodes else None}
    except OSError:
        return None


def _powershell_literal(value):
    return "'" + value.replace("'", "''") + "'"


def _windows_script(*, distro=None, windows_path=None):
    """Return a structured, read-only PowerShell volume observation script."""
    if (distro is None) == (windows_path is None):
        raise p.PolicyError("P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED")
    if distro is not None and not DISTRO_NAME.fullmatch(distro):
        raise p.PolicyError("P3_WSL_DISTRIBUTION_INVALID")
    if windows_path is not None and not windows_path:
        raise p.PolicyError("P3_WINDOWS_PATH_INVALID")
    mode = "wsl-vhdx" if distro is not None else "direct-windows"
    target = _powershell_literal(distro if distro is not None else windows_path)
    lookup = f"""
$ErrorActionPreference = 'Stop'
function Fail([string]$Reason) {{
  [pscustomobject]@{{ status = 'error'; reason = $Reason }} | ConvertTo-Json -Compress
  exit 0
}}
try {{
  $mode = {_powershell_literal(mode)}
  if ($mode -eq 'wsl-vhdx') {{
    $distribution = {target}
    $root = 'Registry::HKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Lxss'
    $rows = @(Get-ChildItem -LiteralPath $root | ForEach-Object {{
      $item = Get-ItemProperty -LiteralPath $_.PSPath
      if ($null -ne $item.DistributionName -and $null -ne $item.BasePath -and $null -ne $item.Version) {{
        [pscustomobject]@{{ DistributionName = [string]$item.DistributionName; BasePath = [string]$item.BasePath; Version = [int]$item.Version; Id = [string]$_.PSChildName }}
      }}
    }} | Where-Object {{ $_.DistributionName -eq $distribution }})
    if ($rows.Count -eq 0) {{ Fail 'P3_WSL_DISTRIBUTION_MISSING' }}
    if ($rows.Count -ne 1) {{ Fail 'P3_WSL_DISTRIBUTION_AMBIGUOUS' }}
    $row = $rows[0]
    if ($row.Version -ne 2) {{ Fail 'P3_WSL_VERSION_UNSUPPORTED' }}
    $base = $row.BasePath
    $vhdxPath = Join-Path -Path $base -ChildPath 'ext4.vhdx'
    $vhdx = Get-Item -LiteralPath $vhdxPath -ErrorAction SilentlyContinue
    if ($null -eq $vhdx -or $vhdx.PSIsContainer) {{ Fail 'P3_WSL_VHDX_MISSING' }}
    $volume = Get-Volume -FilePath $base
    $distributionName = $row.DistributionName
    $distributionId = $row.Id
  }} else {{
    $base = {target}
    $vhdxPath = $null
    $vhdx = $null
    $volume = Get-Volume -FilePath $base
    $distributionName = $null
    $distributionId = $null
  }}
  if ($null -eq $volume -or $null -eq $volume.SizeRemaining -or $null -eq $volume.Size) {{ Fail 'P3_WINDOWS_VOLUME_UNAVAILABLE' }}
  $volumeToken = [string]$volume.UniqueId
  if ([string]::IsNullOrWhiteSpace($volumeToken)) {{ $volumeToken = [string]$volume.DriveLetter + ':' }}
  [pscustomobject]@{{
    status = 'current'
    schema_version = '{WINDOWS_VOLUME_SCHEMA}'
    mode = $mode
    distribution_name = $distributionName
    distribution_id = $distributionId
    base_path = [string]$base
    vhdx_path = if ($null -eq $vhdxPath) {{ $null }} else {{ [string]$vhdxPath }}
    vhdx_apparent_bytes = if ($null -eq $vhdx) {{ $null }} else {{ [uint64]$vhdx.Length }}
    vhdx_physical_bytes = $null
    volume_token = $volumeToken
    volume_letter = [string]$volume.DriveLetter
    filesystem = [string]$volume.FileSystem
    free_bytes = [uint64]$volume.SizeRemaining
    total_bytes = [uint64]$volume.Size
  }} | ConvertTo-Json -Compress
}} catch {{ Fail 'P3_PHYSICAL_HOST_COMMAND_FAILED' }}
"""
    return lookup.strip()


def _windows_target(path):
    match = DIRECT_WINDOWS_PATH.fullmatch(str(path))
    if not match:
        raise p.PolicyError("P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED")
    tail = (match.group(2) or "").replace("/", "\\")
    return match.group(1).upper() + ":\\" + tail if tail else match.group(1).upper() + ":\\"


def _path_for_fd(fd):
    try:
        value = os.readlink(f"/proc/self/fd/{fd}")
    except (OSError, TypeError):
        return None
    if value.endswith(" (deleted)"):
        return None
    return value


def _physical_mapping(path, *, distro=None):
    if path is not None:
        direct = DIRECT_WINDOWS_PATH.fullmatch(str(path))
        if direct:
            return "direct", _windows_target(path), None
        try:
            if os.stat(path).st_dev == os.stat("/").st_dev:
                return "wsl", None, distro or os.environ.get("WSL_DISTRO_NAME")
        except OSError as exc:
            raise p.PolicyError("P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED") from exc
        raise p.PolicyError("P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED")
    return "wsl", None, distro or os.environ.get("WSL_DISTRO_NAME")


def observe_windows_physical(path=None, *, distro=None, runner=subprocess.run,
                             timeout=WINDOWS_TIMEOUT_SECONDS, at=None):
    """Observe the relevant Windows volume without mutating WSL or Windows.

    The PowerShell result is deliberately reduced to sanitized identities. Raw
    registry paths and VHDX paths never leave this function.
    """
    if platform_kind() != "wsl2":
        raise p.PolicyError("P3_PHYSICAL_HOST_NOT_APPLICABLE")
    mode, windows_path, distribution = _physical_mapping(path, distro=distro)
    if mode == "wsl" and not distribution:
        raise p.PolicyError("P3_WSL_DISTRIBUTION_MISSING")
    script = _windows_script(distro=distribution if mode == "wsl" else None,
                             windows_path=windows_path if mode == "direct" else None)
    try:
        completed = runner([WINDOWS_INTEROP, "-NoLogo", "-NoProfile", "-NonInteractive",
                            "-Command", script], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=observation_budget.remaining(timeout), check=False,
                           text=True, encoding="utf-8", errors="strict")
    except FileNotFoundError as exc:
        raise p.PolicyError("P3_PHYSICAL_HOST_INTEROP_UNAVAILABLE") from exc
    except subprocess.TimeoutExpired as exc:
        raise p.PolicyError("P3_PHYSICAL_HOST_TIMEOUT") from exc
    except UnicodeError as exc:
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID") from exc
    except OSError as exc:
        raise p.PolicyError("P3_PHYSICAL_HOST_COMMAND_FAILED") from exc
    stdout = completed.stdout or ""
    if len(stdout.encode("utf-8", "replace")) > MAX_WINDOWS_OUTPUT:
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_LIMIT")
    try:
        value = json.loads(stdout.lstrip("\ufeff").strip())
    except (TypeError, ValueError) as exc:
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID") from exc
    if not isinstance(value, dict):
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    if value.get("status") == "error":
        reason = value.get("reason")
        if not isinstance(reason, str) or not re.fullmatch(r"P3_[A-Z0-9_]{1,120}", reason):
            reason = "P3_PHYSICAL_HOST_COMMAND_FAILED"
        raise p.PolicyError(reason)
    if (completed.returncode != 0 or value.get("status") != "current"
            or value.get("schema_version") != WINDOWS_VOLUME_SCHEMA):
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    required = {"mode", "free_bytes", "total_bytes", "volume_token", "volume_letter", "filesystem",
                "vhdx_apparent_bytes", "vhdx_physical_bytes", "base_path", "vhdx_path",
                "distribution_name", "distribution_id"}
    if set(value) != required | {"status", "schema_version"}:
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    if value["mode"] not in {"wsl-vhdx", "direct-windows"}:
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    if (type(value["free_bytes"]) is not int or type(value["total_bytes"]) is not int
            or value["free_bytes"] < 0 or value["total_bytes"] <= 0
            or value["free_bytes"] > value["total_bytes"]):
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    if not isinstance(value["volume_token"], str) or not value["volume_token"]:
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    if not isinstance(value["filesystem"], str) or not value["filesystem"]:
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    if value["mode"] == "wsl-vhdx":
        if (value["distribution_name"] != distribution or not isinstance(value["distribution_id"], str)
                or not value["distribution_id"] or not isinstance(value["vhdx_path"], str)
                or type(value["vhdx_apparent_bytes"]) is not int or value["vhdx_apparent_bytes"] < 0):
            raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    elif any(value[key] is not None for key in ("distribution_name", "distribution_id", "vhdx_path", "vhdx_apparent_bytes")):
        raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    if value["vhdx_physical_bytes"] is not None:
        if type(value["vhdx_physical_bytes"]) is not int or value["vhdx_physical_bytes"] < 0:
            raise p.PolicyError("P3_PHYSICAL_HOST_OUTPUT_INVALID")
    observed_at = p.utc(at) if at is not None else p.utc(datetime.now(timezone.utc).isoformat())
    volume_identity = hashlib.sha256(value["volume_token"].encode("utf-8")).hexdigest()
    distribution_identity = (hashlib.sha256(
        p.canonical([value["distribution_name"], value["distribution_id"]])).hexdigest()
        if value["distribution_name"] is not None else None)
    backing_identity = hashlib.sha256(p.canonical([
        value["mode"], value["base_path"], value["vhdx_path"], value["distribution_id"]
    ])).hexdigest()
    return {"free_bytes": value["free_bytes"], "observed_at": observed_at,
            "measurement_status": "current", "origin": (
                "windows-powershell-registry-volume" if value["mode"] == "wsl-vhdx"
                else "windows-powershell-direct-volume"),
            "scope": "Windows physical volume capacity for the operation backing store",
            "confidence": "verified", "inode_total": None, "inode_free": None,
            "volume_identity": volume_identity, "backing_identity": backing_identity,
            "distribution_identity": distribution_identity,
            "vhdx_apparent_bytes": value["vhdx_apparent_bytes"],
            "vhdx_physical_bytes": value["vhdx_physical_bytes"],
            "volume_letter": value["volume_letter"], "filesystem": value["filesystem"],
            "mode": value["mode"]}


def requirements(config, action, peak, synthetic, *, exact_virtual_allocation=False):
    b = config["budgets"]
    if type(peak) is not int or peak < 0:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN")
    if exact_virtual_allocation:
        # Q8-003 has an independently administered fixed-block virtual
        # filesystem.  Its signed allocator proof, rather than the ordinary
        # host-filesystem reserve, is the authority for this exact boundary.
        # The caller may set this only after the reviewed mount identity has
        # been admitted.  Keep this branch explicit and schema-compatible so
        # ordinary synthetic and all production paths retain P3 policy
        # reserves.
        if not synthetic or action not in {"archive", "restore"}:
            raise p.PolicyError("P4_ALLOCATION_EXACT_SCOPE_INVALID")
        reserve = 2 * 1024**3
        return {"platform": platform_kind(), "physical_host_applicable": False,
                "synthetic_scope": True, "operation": action,
                "peak_bytes": peak, "destination_required_bytes": max(reserve, peak),
                "source_required_bytes": reserve, "guest_floor_bytes": 0,
                "host_floor_bytes": None,
                "inode_min_free_percent": b["inode_min_free_percent"],
                "freshness_seconds": config["evidence_max_age_seconds"]}
    # Classify by the existing routine reserve, not a competing global budget.
    large = peak > b["routine_reserve_bytes"]
    required = max(b["large_reserve_bytes"] if large else b["routine_reserve_bytes"], peak)
    kind = platform_kind()
    return {"platform": kind, "physical_host_applicable": kind == "wsl2",
            "synthetic_scope": bool(synthetic), "operation": action,
            "peak_bytes": peak, "destination_required_bytes": required,
            "source_required_bytes": b["routine_reserve_bytes"],
            "guest_floor_bytes": b["guest_reserve_bytes"] if kind == "wsl2" and not synthetic else 0,
            "host_floor_bytes": b["host_emergency_bytes"] if kind == "wsl2" and not synthetic else None,
            "inode_min_free_percent": b["inode_min_free_percent"],
            "freshness_seconds": config["evidence_max_age_seconds"]}


def read_only(fd):
    if fd is None:
        return None
    try:
        return bool(os.fstatvfs(fd).f_flag & getattr(os, "ST_RDONLY", 1))
    except (OSError, AttributeError):
        return None


def _aggregate_physical(observations, at):
    if not observations:
        return None
    values = [row["observation"] for row in observations]
    return {"free_bytes": min(row["free_bytes"] for row in values),
            "observed_at": p.utc(at), "measurement_status": "current",
            "origin": "windows-powershell-volume-set",
            "scope": "minimum free bytes across operation backing volumes",
            "confidence": "verified", "inode_total": None, "inode_free": None,
            "volume_identity": p.digest(sorted(row["volume_identity"] for row in values)),
            "backing_identity": p.digest(sorted(row["backing_identity"] for row in values)),
            "distribution_identity": values[0]["distribution_identity"] if len(values) == 1 else None,
            "vhdx_apparent_bytes": values[0]["vhdx_apparent_bytes"] if len(values) == 1 else None,
            "vhdx_physical_bytes": None,
            "volume_letter": values[0]["volume_letter"] if len({row["volume_letter"] for row in values}) == 1 else "mixed",
            "filesystem": values[0]["filesystem"] if len({row["filesystem"] for row in values}) == 1 else "mixed",
            "mode": values[0]["mode"] if len({row["mode"] for row in values}) == 1 else "mixed",
            "observations": [{"role": row["role"], **row["observation"]} for row in observations]}


def _direct_windows_inode_limit_is_unavailable(report):
    return any(item.get("mode") == "direct-windows"
               for item in (report.get("physical_host") or {}).get("observations", []))


def _row_complete(row, report, *, role):
    if row is None:
        return False
    if row["inode_total"] is not None and row["inode_free"] is not None:
        return True
    # Windows-mounted 9P/DrvFs filesystems do not expose reliable Linux inode
    # totals. The authoritative Windows volume observation still supplies the
    # applicable free-space check; do not invent an inode count.
    return role == "destination" and _direct_windows_inode_limit_is_unavailable(report)


def observe(source, destination, at, req, *, provider, source_path=None, destination_path=None,
            host_observer=observe_windows_physical):
    same = destination is not None and identity(source)["device"] == identity(destination)["device"]
    source_obs = observation(source, at, "source-filesystem")
    dest_obs = observation(destination, at, "destination-filesystem")
    host_error = None
    physical = None
    if req["physical_host_applicable"] and not req["synthetic_scope"]:
        host_rows = []
        targets = [("source", source, source_path or _path_for_fd(source))]
        if destination is not None:
            targets.append(("destination", destination, destination_path or _path_for_fd(destination)))
        seen = set()
        host_cache = {}
        for role, fd, path in targets:
            if fd is None:
                continue
            try:
                # Source and destination commonly share one WSL volume.  A
                # single capacity observation is authoritative for that
                # volume at this transition; re-running PowerShell for the
                # second descriptor both slows P3 revalidation and creates a
                # needless interval in which the two readings can disagree.
                mode, windows_path, distribution = _physical_mapping(path)
                volume_key = (os.fstat(fd).st_dev, identity(fd)["mount"],
                              mode, windows_path[:3] if windows_path else distribution)
                host = host_cache.get(volume_key)
                if host is None:
                    host = host_observer(path, at=at)
                    host_cache[volume_key] = host
                # Keep source/destination roles even when they share a
                # physical volume; the aggregate is a minimum, never a sum.
                key = (role, host["volume_identity"])
                if key not in seen:
                    host_rows.append({"role": role, "observation": host})
                    seen.add(key)
            except p.PolicyError as exc:
                host_error = str(exc)
                break
        physical = _aggregate_physical(host_rows, at) if host_error is None else None
        if physical is None and host_error is None:
            host_error = "P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED"
    return {"requirements": req, "observed_at": p.utc(at), "source": source_obs,
            "destination": dest_obs, "guest": source_obs if req["platform"] == "wsl2" else None,
            "physical_host": physical, "physical_host_error": host_error,
            "nas": dest_obs if provider == "nas" else None,
            "same_filesystem": same, "destination_applicable": destination is not None,
            "source_read_only": read_only(source), "destination_read_only": read_only(destination),
            "physical_host_status": (
                "not_applicable" if not req["physical_host_applicable"] else
                "synthetic_only_not_asserted" if req["synthetic_scope"] else
                "current" if physical is not None else "unknown_required"),
            "complete": _row_complete(source_obs, {"physical_host": physical}, role="source")
                        and (destination is None or _row_complete(dest_obs, {"physical_host": physical}, role="destination"))
                        and (not req["physical_host_applicable"] or req["synthetic_scope"] or physical is not None)}


def admit(report, *, at=None):
    req = report["requirements"]
    if req["platform"] == "unsupported":
        raise p.PolicyError("P3_PLATFORM_UNSUPPORTED")
    if req["physical_host_applicable"] and not req["synthetic_scope"]:
        if report.get("physical_host_status") != "current" or report.get("physical_host") is None:
            raise p.PolicyError(report.get("physical_host_error") or "P3_PHYSICAL_HOST_CAPACITY_UNPROVEN")
        host = report["physical_host"]
        if at is not None and not p.fresh(host.get("observed_at"), p.instant(at), req.get("freshness_seconds", 86400)):
            raise p.PolicyError("P3_CAPACITY_STALE")
        if host["free_bytes"] < req["host_floor_bytes"] + req["peak_bytes"]:
            raise p.PolicyError("P3_CAPACITY_INSUFFICIENT")
    for field in ("source_read_only", "destination_read_only"):
        if field == "destination_read_only" and not report["destination_applicable"]:
            continue
        if report[field] is None:
            raise p.PolicyError("P3_CAPACITY_UNKNOWN")
        if report[field]:
            raise p.PolicyError("P3_FILESYSTEM_READ_ONLY")
    def check(row, minimum, *, role):
        if row is None or not _row_complete(row, report, role=role):
            raise p.PolicyError("P3_CAPACITY_UNKNOWN")
        if row["inode_total"] is None or row["inode_free"] is None:
            return
        if (row["free_bytes"] < minimum or row["inode_free"] < 8
                or row["inode_free"] * 100 < row["inode_total"] * req["inode_min_free_percent"]):
            raise p.PolicyError("P3_CAPACITY_INSUFFICIENT")
    source_required = req["source_required_bytes"] + req["guest_floor_bytes"]
    if report["same_filesystem"]:
        check(report["source"], max(source_required, req["destination_required_bytes"] + req["guest_floor_bytes"]), role="source")
    else:
        check(report["source"], source_required, role="source")
        if report["destination"] is not None:
            check(report["destination"], req["destination_required_bytes"], role="destination")
    if (report["destination_applicable"] or req["operation"] in {"archive", "restore"}) and report["destination"] is None:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN")
    if at is not None:
        for row in (report.get("source"), report.get("destination"), report.get("guest")):
            if row is not None and not p.fresh(row.get("observed_at"), p.instant(at), req.get("freshness_seconds", 86400)):
                raise p.PolicyError("P3_CAPACITY_STALE")


def workspace_observation(root, at):
    """Actual bounded read-only workspace and backing-volume observation."""
    from dev_storage_fs import absolute_dir
    with absolute_dir(root) as fd:
        platform_name = platform_kind()
        source = observation(fd, at, "developer-workspace-filesystem")
        physical, physical_error = None, None
        if platform_name == "wsl2":
            try:
                physical = observe_windows_physical(str(Path(root).absolute()), at=at)
            except p.PolicyError as exc:
                physical_error = str(exc)
        return {"platform": platform_name, "observed_at": p.utc(at),
                "source": source, "guest": source if platform_name == "wsl2" else None,
                "physical_host": physical, "physical_host_error": physical_error,
                "physical_host_status": ("current" if physical is not None else "unknown_required")
                if platform_name == "wsl2" else "not_applicable",
                "complete": source is not None and (platform_name != "wsl2" or physical is not None),
                "execution_authorization": False}
