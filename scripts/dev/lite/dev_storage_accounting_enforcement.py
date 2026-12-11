"""Capability discovery and fail-closed enforcement adapters for P4.

This module separates what the Dev-PC can observe from what a kernel-backed
boundary actually enforces.  ``statvfs`` and ``st_blocks`` remain observation
only.  Physical allocation is accepted only from a reviewed quota-backed
boundary; a plain directory never becomes a quota by assertion.  cgroup v2 is
used for service memory/process limits when an already delegated boundary is
provided; the adapter never enables controllers or adopts an existing scope.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import stat

import dev_storage_policy as p
from dev_storage_fs import identity


CGROUP_ROOT = Path("/sys/fs/cgroup")
DISCOVERY_VERSION = "pocketlab-lite.p4-enforcement-discovery/v1"
PHYSICAL_VERSION = "pocketlab-lite.p4-physical-enforcement/v1"
SERVICE_VERSION = "pocketlab-lite.p4-service-enforcement/v1"
STANDARD_ADMISSION_VERSION = "pocketlab-lite.p4-standard-admission/v1"
HEX64 = re.compile(r"^[a-f0-9]{64}$")
HEX32 = re.compile(r"^[a-f0-9]{32}$")
OWNER_MARKER = ".pocketlab-p4-qualification-owner.json"


def _fail(reason):
    raise p.PolicyError("P4_ACCOUNTING_ENFORCEMENT_" + reason)


def _now():
    return p.utc(datetime.now(timezone.utc).isoformat())


def _mount_type(path):
    try:
        wanted = os.stat(path).st_dev
        raw = Path("/proc/self/mountinfo").read_text(encoding="ascii")
    except (OSError, UnicodeError) as exc:
        raise p.PolicyError("P4_ACCOUNTING_ENFORCEMENT_MOUNT_UNAVAILABLE") from exc
    best = None
    for line in raw.splitlines():
        left_right = line.split(" - ", 1)
        if len(left_right) != 2:
            continue
        left, right = left_right
        fields = left.split()
        if len(fields) < 5 or right.split() == []:
            continue
        try:
            if os.stat(fields[4]).st_dev != wanted:
                continue
        except OSError:
            continue
        mountpoint = fields[4].replace("\\040", " ")
        if best is None or len(mountpoint) > len(best[0]):
            best = (mountpoint, right.split()[0])
    if best is None:
        _fail("MOUNT_UNAVAILABLE")
    return best


def _private_dir(path):
    path = Path(path)
    if not path.is_absolute() or not path.is_dir() or path.is_symlink():
        _fail("BOUNDARY_PATH_INVALID")
    if path.stat().st_mode & 0o077:
        _fail("BOUNDARY_NOT_PRIVATE")
    return path


def capability_discovery(path):
    """Return sanitized local capability facts without changing state."""
    path = _private_dir(path)
    statvfs = os.statvfs(path)
    filesystem = _mount_type(path)
    cgroup_mount = None
    controllers = []
    subtree = []
    cgroup_type = None
    cgroup_writable = False
    if CGROUP_ROOT.is_dir():
        cgroup_mount = str(CGROUP_ROOT)
        try:
            controllers = Path(CGROUP_ROOT / "cgroup.controllers").read_text(encoding="ascii").split()
        except (OSError, UnicodeError):
            controllers = []
        try:
            subtree = Path(CGROUP_ROOT / "cgroup.subtree_control").read_text(encoding="ascii").split()
        except (OSError, UnicodeError):
            subtree = []
        try:
            cgroup_type = Path(CGROUP_ROOT / "cgroup.type").read_text(encoding="ascii").strip()
        except (FileNotFoundError, OSError, UnicodeError):
            # Some WSL kernels omit this optional descriptor.  Preserve the
            # other read-only observations while remaining fail-closed.
            cgroup_type = None
        cgroup_writable = os.access(CGROUP_ROOT, os.W_OK)
    quota_options = []
    try:
        for line in Path("/proc/self/mountinfo").read_text(encoding="ascii").splitlines():
            if " - " not in line:
                continue
            left, right = line.split(" - ", 1)
            fields = left.split()
            if len(fields) >= 6 and os.path.normpath(fields[4]) == os.path.normpath(_mount_type(path)[0]):
                quota_options = [item for item in fields[5].split(",") + right.split()[2].split(",")
                                 if "quota" in item.lower()]
                break
    except (OSError, UnicodeError, IndexError):
        quota_options = []
    return {
        "schema_version": DISCOVERY_VERSION,
        "observed_at": _now(),
        "environment": "wsl2" if "microsoft" in os.uname().release.lower() else "linux",
        "filesystem": {"mountpoint": filesystem[0], "type": filesystem[1],
                        "device_identity": p.digest({"device": statvfs.f_blocks, "mount": filesystem[0]}),
                        "free_bytes": statvfs.f_bavail * statvfs.f_frsize,
                        "free_inodes": statvfs.f_favail},
        "quota": {"mount_options": sorted(set(quota_options)),
                  "project_quota_observed": "prjquota" in quota_options,
                  "supported": filesystem[1] in {"xfs", "ext4"} and "prjquota" in quota_options},
        "cgroup_v2": {"mount": cgroup_mount, "controllers": sorted(set(controllers)),
                      "delegated_controllers": sorted(set(subtree)), "type": cgroup_type,
                      "root_writable": cgroup_writable,
                      "service_limits_supported": cgroup_writable and {"memory", "pids"} <= set(subtree)},
        "unprivileged_provisioning": {"directory": True, "quota": False,
                                       "cgroup": False},
    }


def native_boundary(path):
    """Describe a private WSL/Linux directory for Standard admission.

    This is an observation of the mounted guest filesystem.  It is not a
    quota, a host-volume guarantee, or an independently administered
    physical boundary.
    """
    path = _private_dir(path)
    values = os.statvfs(path)
    if values.f_frsize <= 0 or values.f_bavail < 0 or values.f_favail < 0:
        _fail("STANDARD_CAPACITY_UNAVAILABLE")
    info = path.stat()
    mountpoint, filesystem_type = _mount_type(path)
    filesystem_identity = p.digest({"device": info.st_dev, "mount": mountpoint,
                                    "filesystem_type": filesystem_type})
    return {
        "schema_version": STANDARD_ADMISSION_VERSION,
        "path_digest": p.digest(str(path)),
        "root_identity": p.digest({"device": info.st_dev, "inode": info.st_ino,
                                    "mode": stat.S_IMODE(info.st_mode)}),
        "filesystem_identity": filesystem_identity,
        "filesystem_type": filesystem_type,
        "mount_identity": p.digest({"mountpoint": mountpoint, "type": filesystem_type}),
        "free_bytes": values.f_bavail * values.f_frsize,
        "free_inodes": values.f_favail,
        "observation": "statvfs_guest_filesystem",
        "kernel_enforced": False,
    }


def standard_admission(boundaries, *, required_bytes, required_inodes,
                       protected_free_bytes, protected_free_inodes,
                       outstanding_bytes=0, outstanding_inodes=0):
    """Apply the Standard application-level capacity admission formula."""
    if (not isinstance(boundaries, list) or not boundaries
            or type(required_bytes) is not int or required_bytes <= 0
            or type(required_inodes) is not int or required_inodes <= 0
            or type(protected_free_bytes) is not int or protected_free_bytes < 0
            or type(protected_free_inodes) is not int or protected_free_inodes < 0
            or type(outstanding_bytes) is not int or outstanding_bytes < 0
            or type(outstanding_inodes) is not int or outstanding_inodes < 0):
        _fail("STANDARD_ADMISSION_INVALID")
    results = []
    seen = set()
    for current in boundaries:
        if not isinstance(current, dict):
            _fail("STANDARD_BOUNDARY_INVALID")
        filesystem = current.get("filesystem_identity")
        if (not isinstance(filesystem, str) or not HEX64.fullmatch(filesystem)
                or filesystem in seen):
            _fail("STANDARD_BOUNDARY_MISMATCH")
        seen.add(filesystem)
        if (type(current.get("free_bytes")) is not int
                or type(current.get("free_inodes")) is not int
                or current["free_bytes"] < 0 or current["free_inodes"] < 0):
            _fail("STANDARD_CAPACITY_INVALID")
        available_bytes = max(0, current["free_bytes"] - protected_free_bytes - outstanding_bytes)
        available_inodes = max(0, current["free_inodes"] - protected_free_inodes - outstanding_inodes)
        if required_bytes > available_bytes:
            _fail("STANDARD_BYTES_INSUFFICIENT")
        if required_inodes > available_inodes:
            _fail("STANDARD_INODES_INSUFFICIENT")
        results.append({
            "filesystem_identity": filesystem,
            "free_bytes": current["free_bytes"],
            "free_inodes": current["free_inodes"],
            "protected_free_bytes": protected_free_bytes,
            "protected_free_inodes": protected_free_inodes,
            "outstanding_reserved_bytes": outstanding_bytes,
            "outstanding_reserved_inodes": outstanding_inodes,
            "required_bytes": required_bytes,
            "required_inodes": required_inodes,
            "allocatable_bytes": available_bytes,
            "allocatable_inodes": available_inodes,
        })
    result = {"schema_version": STANDARD_ADMISSION_VERSION,
              "guarantee": "managed_application_reservation_only",
              "kernel_enforced": False}
    result.update(results[0])
    if len(results) > 1:
        result["boundaries"] = results
    return result


class PhysicalQuotaAdapter:
    """Kernel-backed physical boundary adapter; no directory fallback."""

    def __init__(self, boundary):
        if not isinstance(boundary, dict):
            _fail("PHYSICAL_BOUNDARY_INVALID")
        self.boundary = boundary
        self.path = _private_dir(boundary.get("path", ""))
        self.discovery = capability_discovery(self.path)
        self.supported = bool(
            boundary.get("mechanism") == "project_quota"
            and boundary.get("kernel_enforced") is True
            and self.discovery["quota"]["supported"]
            and boundary.get("filesystem_identity") == self.discovery["filesystem"]["device_identity"]
        )

    def capabilities(self):
        return {"adapter": PHYSICAL_VERSION, "supported": self.supported,
                "enforcement": "exclusive_project_quota" if self.supported else "unsupported",
                "guarantees": ["allocation_time", "aggregate_bytes", "inode_reserve"] if self.supported else [],
                "unsupported": [] if self.supported else ["project_quota_not_observed"]}

    def reserve(self, limits):
        if not self.supported:
            _fail("PHYSICAL_QUOTA_UNAVAILABLE")
        if not isinstance(limits, dict) or limits.get("aggregate_storage_bytes", 0) <= 0:
            _fail("PHYSICAL_LIMIT_INVALID")
        # The quota administrator owns the project-id assignment and quota
        # update.  This adapter only admits an already reviewed, kernel-backed
        # boundary; it never invokes setquota or mutates the host.
        return {"status": "reserved", "mechanism": "project_quota",
                "boundary_identity": self.boundary["boundary_identity"],
                "reservation_digest": p.digest(limits)}


class CgroupV2Adapter:
    """Use an already delegated cgroup v2 scope for service enforcement."""

    def __init__(self, boundary):
        if not isinstance(boundary, dict):
            _fail("SERVICE_BOUNDARY_INVALID")
        path = Path(boundary.get("path", ""))
        if (not path.is_absolute() or path == CGROUP_ROOT or
                not path.is_relative_to(CGROUP_ROOT) or path.is_symlink()):
            _fail("SERVICE_BOUNDARY_INVALID")
        self.path = path
        self.boundary = boundary
        _fd = -1
        try:
            _fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            self.identity = p.digest(identity(_fd))
        except OSError as exc:
            raise p.PolicyError("P4_ACCOUNTING_ENFORCEMENT_SERVICE_UNAVAILABLE") from exc
        finally:
            try:
                if _fd >= 0:
                    os.close(_fd)
            except OSError:
                pass
        self.controllers = self._read("cgroup.controllers").split()
        self.subtree = self._read("cgroup.subtree_control").split()
        self.supported = ("memory" in set(self.controllers)
                          and "pids" in set(self.controllers)
                          and all((self.path / name).is_file() for name in
                                  ("memory.max", "memory.swap.max", "pids.max",
                                   "memory.peak", "pids.peak", "memory.events",
                                   "pids.events", "cgroup.events", "cpu.stat")))
        if boundary.get("boundary_identity") != p.digest({"path": str(path), "identity": self.identity}):
            _fail("SERVICE_BOUNDARY_IDENTITY_CHANGED")

    def _read(self, name):
        try:
            return (self.path / name).read_text(encoding="ascii").strip()
        except (OSError, UnicodeError) as exc:
            raise p.PolicyError("P4_ACCOUNTING_ENFORCEMENT_SERVICE_UNAVAILABLE") from exc

    def _integer(self, name):
        value = self._read(name)
        if not re.fullmatch(r"[0-9]+", value):
            _fail("SERVICE_COUNTER_INVALID")
        return int(value)

    def capabilities(self):
        return {"adapter": SERVICE_VERSION, "supported": self.supported,
                "enforcement": "cgroup_v2_memory_pids" if self.supported else "unsupported",
                "guarantees": ["memory.max", "memory.swap.max", "pids.max"] if self.supported else [],
                "unsupported": [] if self.supported else ["delegated_controllers_missing"]}

    def admit(self, limits):
        if not self.supported:
            _fail("SERVICE_CGROUP_UNAVAILABLE")
        if type(limits.get("memory_bytes")) is not int or type(limits.get("processes")) is not int:
            _fail("SERVICE_LIMIT_INVALID")
        # Only a delegated child owned by the authority may be configured.
        # Never enable controllers or write to a caller-selected ancestor.
        for name, expected in (("memory.max", limits["memory_bytes"]),
                               ("memory.swap.max", 0), ("pids.max", limits["processes"])):
            current = self._read(name)
            if current != str(expected):
                _fail("SERVICE_LIMIT_CHANGED")
        return {"status": "admitted", "boundary_identity": self.boundary["boundary_identity"],
                "limits": {"memory_bytes": limits["memory_bytes"], "processes": limits["processes"]}}

    def measure(self):
        if not self.supported:
            _fail("SERVICE_CGROUP_UNAVAILABLE")
        return {"cpu_usec": self._cpu_usec(), "memory_peak_bytes": self._integer("memory.peak"),
                "process_peak": self._integer("pids.peak"),
                "memory_events": self._events("memory.events"),
                "pids_events": self._events("pids.events"),
                "populated": self._events("cgroup.events").get("populated", 0)}

    def begin(self):
        """Capture an authority-owned baseline for this dedicated scope."""
        return self.measure()

    def _events(self, name):
        values = {}
        for line in self._read(name).splitlines():
            parts = line.split()
            if len(parts) != 2 or not parts[1].isdigit():
                _fail("SERVICE_COUNTER_INVALID")
            values[parts[0]] = int(parts[1])
        return values

    def _cpu_usec(self):
        for line in self._read("cpu.stat").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0] == "usage_usec" and parts[1].isdigit():
                return int(parts[1])
        _fail("SERVICE_COUNTER_INVALID")

    def finalize(self, limits, start):
        if not isinstance(start, dict):
            _fail("SERVICE_BASELINE_UNAVAILABLE")
        result = self.measure()
        events = result["memory_events"]
        pids = result["pids_events"]
        start_memory = start.get("memory_events", {})
        start_pids = start.get("pids_events", {})
        for key in ("oom", "oom_kill", "max"):
            if events.get(key, 0) < start_memory.get(key, 0) or pids.get(key, 0) < start_pids.get(key, 0):
                _fail("SERVICE_COUNTER_REGRESSED")
        result["cpu_usec"] = result["cpu_usec"] - start.get("cpu_usec", 0)
        result["memory_events"] = {
            key: events.get(key, 0) - start_memory.get(key, 0)
            for key in set(events) | set(start_memory)}
        result["pids_events"] = {
            key: pids.get(key, 0) - start_pids.get(key, 0)
            for key in set(pids) | set(start_pids)}
        if (result["populated"] != 0
                or result["memory_events"].get("oom", 0)
                or result["memory_events"].get("oom_kill", 0)
                or result["pids_events"].get("max", 0)
                or result["memory_peak_bytes"] > limits["memory_bytes"]
                or result["process_peak"] > limits["processes"]
                or result["cpu_usec"] > limits["cpu_usec"]):
            _fail("SERVICE_LIMIT_VIOLATION")
        return result


def provisioning_plan(workspace, *, physical=True, service=True):
    """Create a sanitized, non-mutating plan for an isolated qualification run."""
    workspace = Path(workspace)
    discovery = capability_discovery(workspace)
    return {"schema_version": "pocketlab-lite.p4-enforcement-provisioning/v1",
            "workspace": p.digest(str(workspace)), "created_at": _now(),
            "standard": {"requested": True, "supported": True,
                          "mechanism": "native_statvfs_managed_reservation",
                          "kernel_enforced": False,
                          "limitations": ["guest_filesystem_capacity_only",
                                          "external_writers_not_contained",
                                          "sampled_process_observation"]},
            "physical": {"requested": physical, "supported": discovery["quota"]["supported"],
                         "required_privilege": "independent-quota-administrator" if physical else None},
            "service": {"requested": service, "supported": discovery["cgroup_v2"]["service_limits_supported"],
                        "required_privilege": "delegated-cgroup-owner" if service else None},
            "teardown": {"owner_marker_required": True, "delete_only_owned": True,
                         "mounts_created": False, "system_configuration_changed": False},
            "execution_authorization": False}


def provision_workspace(parent, run_id):
    """Create one private, marker-owned disposable qualification workspace."""
    parent = _private_dir(parent)
    if not HEX32.fullmatch(run_id or ""):
        _fail("RUN_ID_INVALID")
    path = parent / ("pocketlab-p4-qualification-" + run_id)
    if path.exists() or path.is_symlink():
        _fail("WORKSPACE_OCCUPIED")
    os.mkdir(path, 0o700)
    marker = {"schema_version": "pocketlab-lite.p4-qualification-owner/v1",
              "run_id": run_id, "workspace": p.digest(str(path)),
              "owner": "dev-storage-c2", "execution_authorization": False}
    try:
        fd = os.open(path / OWNER_MARKER,
                     os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(p.canonical(marker))
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            path.rmdir()
        except OSError:
            pass
        raise
    return {"path": str(path), "marker": marker, "execution_authorization": False}


def _owned_tree(path):
    for current, dirs, files in os.walk(path, topdown=True, followlinks=False):
        current_path = Path(current)
        if os.path.ismount(current_path):
            _fail("TEARDOWN_MOUNT_PRESENT")
        for name in [*dirs, *files]:
            child = current_path / name
            if child.is_symlink() or os.path.ismount(child):
                _fail("TEARDOWN_UNSAFE_ENTRY")


def teardown_workspace(path, run_id, *, allow_delete=False):
    """Delete only a marker-owned empty/disposable workspace after revalidation."""
    path = Path(path)
    if (not allow_delete or not path.is_absolute() or path.name != "pocketlab-p4-qualification-" + str(run_id)
            or not HEX32.fullmatch(run_id or "") or path.is_symlink()
            or not path.is_dir() or os.path.ismount(path)):
        _fail("TEARDOWN_NOT_AUTHORIZED")
    marker_path = path / OWNER_MARKER
    if marker_path.is_symlink() or not marker_path.is_file() or marker_path.stat().st_mode & 0o077:
        _fail("TEARDOWN_MARKER_INVALID")
    marker = p.load_json(marker_path, limit=4096)
    expected = {"schema_version": "pocketlab-lite.p4-qualification-owner/v1",
                "run_id": run_id, "workspace": p.digest(str(path)),
                "owner": "dev-storage-c2", "execution_authorization": False}
    if marker != expected:
        _fail("TEARDOWN_OWNERSHIP_CHANGED")
    _owned_tree(path)
    shutil.rmtree(path)
    return {"path": str(path), "removed": True, "execution_authorization": False}


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    discover = sub.add_parser("discover")
    discover.add_argument("workspace", type=Path)
    plan = sub.add_parser("plan")
    plan.add_argument("workspace", type=Path)
    provision = sub.add_parser("provision")
    provision.add_argument("parent", type=Path)
    provision.add_argument("run_id")
    teardown = sub.add_parser("teardown")
    teardown.add_argument("workspace", type=Path)
    teardown.add_argument("run_id")
    teardown.add_argument("--allow-delete", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "discover":
            result = capability_discovery(args.workspace)
        elif args.command == "plan":
            result = provisioning_plan(args.workspace)
        elif args.command == "provision":
            result = provision_workspace(args.parent, args.run_id)
        else:
            result = teardown_workspace(args.workspace, args.run_id,
                                        allow_delete=args.allow_delete)
        print(p.canonical(result).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, p.PolicyError) as exc:
        print("P4 enforcement operation blocked:",
              str(exc) if str(exc).startswith("P4_") else "P4_ACCOUNTING_ENFORCEMENT_ERROR")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
