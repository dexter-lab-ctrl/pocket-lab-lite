"""Operation-specific resource observations, using existing P2 policy reserves."""
import os
import platform

import dev_storage_policy as p
from dev_storage_fs import identity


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


def requirements(config, action, peak, synthetic):
    b = config["budgets"]
    if type(peak) is not int or peak < 0:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN")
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
            "inode_min_free_percent": b["inode_min_free_percent"]}


def read_only(fd):
    if fd is None:
        return None
    try:
        return bool(os.fstatvfs(fd).f_flag & getattr(os, "ST_RDONLY", 1))
    except (OSError, AttributeError):
        return None


def observe(source, destination, at, req, *, provider):
    same = destination is not None and identity(source)["device"] == identity(destination)["device"]
    source_obs = observation(source, at, "source-filesystem")
    dest_obs = observation(destination, at, "destination-filesystem")
    return {"requirements": req, "observed_at": p.utc(at), "source": source_obs,
            "destination": dest_obs, "guest": source_obs if req["platform"] == "wsl2" else None,
            "physical_host": None, "nas": dest_obs if provider == "nas" else None,
            "same_filesystem": same, "destination_applicable": destination is not None,
            "source_read_only": read_only(source), "destination_read_only": read_only(destination),
            "physical_host_status": (
                "not_applicable" if not req["physical_host_applicable"] else
                "synthetic_only_not_asserted" if req["synthetic_scope"] else "unknown_required"),
            "complete": source_obs is not None and source_obs["inode_total"] is not None
                        and (destination is None or (dest_obs is not None and dest_obs["inode_total"] is not None))
                        and not req["physical_host_applicable"]}


def admit(report):
    req = report["requirements"]
    if req["platform"] == "unsupported":
        raise p.PolicyError("P3_PLATFORM_UNSUPPORTED")
    if req["physical_host_applicable"] and not req["synthetic_scope"]:
        # No authoritative Windows volume adapter is registered yet. Never
        # substitute WSL statvfs for physical host free capacity.
        raise p.PolicyError("P3_PHYSICAL_HOST_CAPACITY_UNPROVEN")
    for field in ("source_read_only", "destination_read_only"):
        if field == "destination_read_only" and not report["destination_applicable"]:
            continue
        if report[field] is None:
            raise p.PolicyError("P3_CAPACITY_UNKNOWN")
        if report[field]:
            raise p.PolicyError("P3_FILESYSTEM_READ_ONLY")
    def check(row, minimum):
        if row is None or row["inode_total"] is None or row["inode_free"] is None:
            raise p.PolicyError("P3_CAPACITY_UNKNOWN")
        if (row["free_bytes"] < minimum or row["inode_free"] < 8
                or row["inode_free"] * 100 < row["inode_total"] * req["inode_min_free_percent"]):
            raise p.PolicyError("P3_CAPACITY_INSUFFICIENT")
    source_required = req["source_required_bytes"] + req["guest_floor_bytes"]
    if report["same_filesystem"]:
        check(report["source"], max(source_required, req["destination_required_bytes"] + req["guest_floor_bytes"]))
    else:
        check(report["source"], source_required)
        if report["destination"] is not None:
            check(report["destination"], req["destination_required_bytes"])
    if (report["destination_applicable"] or req["operation"] in {"archive", "restore"}) and report["destination"] is None:
        raise p.PolicyError("P3_CAPACITY_UNKNOWN")


def workspace_observation(root, at):
    """Actual read-only local observation; no claim about an unproven host volume."""
    from dev_storage_fs import absolute_dir
    with absolute_dir(root) as fd:
        platform_name = platform_kind()
        source = observation(fd, at, "developer-workspace-filesystem")
        return {"platform": platform_name, "observed_at": p.utc(at),
                "source": source, "guest": source if platform_name == "wsl2" else None,
                "physical_host": None,
                "physical_host_status": "unknown_required" if platform_name == "wsl2" else "not_applicable",
                "execution_authorization": False}
