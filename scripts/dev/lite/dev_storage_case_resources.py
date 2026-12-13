"""Independent Linux cgroup-v2 qualification resource collection.

Only a fresh child of a separately reviewed, delegated cgroup is used. No
controller enablement, mount, privilege elevation, or existing group adoption.
Filesystem capacity samples are not attributed disk-peak measurements.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import signal
import sys
import time
import uuid

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, identity, relative_dir, same_mount

CGROUP = Path("/sys/fs/cgroup")
LIMIT = 65536
VERSION = "pocketlab-lite.p4-case-resources/v1"


def read(fd, name):
    with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd), "rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise p.PolicyError("P4_CASE_RESOURCE_COUNTER_LIMIT")
    return raw.decode("ascii").strip()


def write(fd, name, value):
    with os.fdopen(os.open(name, os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd), "wb", buffering=0) as stream:
        raw = (str(value) + "\n").encode("ascii")
        if stream.write(raw) != len(raw):
            raise p.PolicyError("P4_CASE_RESOURCE_WRITE_INCOMPLETE")


def integer(value):
    if not re.fullmatch(r"[0-9]{1,20}", value):
        raise p.PolicyError("P4_CASE_RESOURCE_COUNTER_INVALID")
    return int(value)


def counters(value):
    result = {}
    for line in value.splitlines():
        name, number = line.split()
        if name in result:
            raise p.PolicyError("P4_CASE_RESOURCE_COUNTER_INVALID")
        result[name] = integer(number)
    return result


def capacity(fd):
    value = os.fstatvfs(fd)
    if value.f_frsize <= 0 or value.f_bavail < 0 or not 0 <= value.f_favail <= value.f_files or not value.f_files:
        raise p.PolicyError("P4_CASE_RESOURCE_CAPACITY_UNAVAILABLE")
    return {"filesystem_identity": p.digest(identity(fd)), "free_bytes": value.f_bavail * value.f_frsize,
            "free_inodes": value.f_favail}


def parent_binding(path, fd):
    return p.digest([str(path), identity(fd)])


class Scope:
    def __init__(self, parent, fd, name, budget, root_fd, output_fd,
                 accounting_scope=None, deadline=None, *, whole_case=False,
                 initial_state=None):
        self.parent, self.fd, self.name = parent, fd, name
        self.group = identity(fd)
        self.budget = budget
        self.root_fd, self.output_fd = root_fd, output_fd
        self.accounting = accounting_scope
        self.deadline = deadline
        self.whole_case = whole_case
        self.owner_pid = os.getpid() if whole_case else None
        if initial_state is not None:
            if (not whole_case or initial_state.get("group") != self.group
                    or initial_state.get("owner_pid") != self.owner_pid):
                raise p.PolicyError("P4_CASE_RESOURCE_SCOPE_CHANGED")
            self.before = initial_state["before"]
        else:
            self.before = [capacity(root_fd), capacity(output_fd)]
        self.minima = [dict(row) for row in self.before]
        self.samples = 1
        self.cpu_start = (initial_state["cpu_start"] if initial_state is not None
                          else counters(read(fd, "cpu.stat"))["usage_usec"])
        self.memory_start = (initial_state["memory_start"] if initial_state is not None
                             else counters(read(fd, "memory.events")))
        self.pids_start = (initial_state["pids_start"] if initial_state is not None
                           else counters(read(fd, "pids.events")))
        if self.child_populated():
            raise p.PolicyError("P4_CASE_RESOURCE_SCOPE_NONEMPTY")

    def stable(self):
        with relative_dir(self.parent, self.name) as current:
            if identity(current) != self.group:
                raise p.PolicyError("P4_CASE_RESOURCE_SCOPE_CHANGED")

    def deadline_stable(self):
        if getattr(self, "deadline", None) is not None and time.monotonic() >= self.deadline:
            raise p.PolicyError("P4_CASE_DEADLINE_EXCEEDED")

    def limits_stable(self):
        self.stable()
        for key, value in (("memory.max", self.budget["memory_bytes"]),
                           ("memory.swap.max", 0), ("pids.max", self.budget["processes"])):
            if read(self.fd, key) != str(value):
                raise p.PolicyError("P4_CASE_RESOURCE_LIMIT_CHANGED")

    def process_ids(self):
        values = read(self.fd, "cgroup.procs").splitlines()
        if any(not value.isdigit() or int(value) <= 0 for value in values):
            raise p.PolicyError("P4_CASE_RESOURCE_COUNTER_INVALID")
        return {int(value) for value in values}

    def child_populated(self):
        if not self.whole_case:
            return self.populated()
        return bool(self.process_ids() - {self.owner_pid})

    def populated(self):
        self.stable()
        value = counters(read(self.fd, "cgroup.events"))["populated"]
        if value not in (0, 1):
            raise p.PolicyError("P4_CASE_RESOURCE_COUNTER_INVALID")
        return bool(value)

    def attach(self, pid):
        self.deadline_stable()
        self.limits_stable()
        current = self.process_ids() if self.whole_case else set()
        if self.whole_case:
            # A child inherits the collector's cgroup before the gate opens;
            # unlike the ordinary child-cgroup mode it is already inside the
            # exact whole-case boundary.  Accept only that one gated child,
            # never an unrelated resident process.
            if current not in ({self.owner_pid}, {self.owner_pid, pid}):
                raise p.PolicyError("P4_CASE_RESOURCE_SCOPE_NONEMPTY")
        elif self.populated():
            raise p.PolicyError("P4_CASE_RESOURCE_SCOPE_NONEMPTY")
        if not self.whole_case or current == {self.owner_pid}:
            write(self.fd, "cgroup.procs", pid)
        expected = {self.owner_pid, pid} if self.whole_case else {pid}
        if self.process_ids() != expected:
            raise p.PolicyError("P4_CASE_RESOURCE_ATTACHMENT_CHANGED")
        self.limits_stable()

    def sample(self, *, accounting=None):
        filesystem_sampling = (getattr(self, "filesystem_sampling", True)
                               if accounting is None else accounting)
        self.deadline_stable()
        self.limits_stable()
        self.samples += 1
        for old, new in zip(self.minima, (capacity(self.root_fd), capacity(self.output_fd))):
            if old["filesystem_identity"] != new["filesystem_identity"]:
                raise p.PolicyError("P4_CASE_RESOURCE_CAPACITY_CHANGED")
            for key in ("free_bytes", "free_inodes"):
                old[key] = min(old[key], new[key])
        cpu = counters(read(self.fd, "cpu.stat"))["usage_usec"] - self.cpu_start
        if cpu < 0 or cpu > self.budget["cpu_usec"]:
            raise p.PolicyError("P4_CASE_CPU_BUDGET_EXCEEDED")
        memory = counters(read(self.fd, "memory.events"))
        pids = counters(read(self.fd, "pids.events"))
        if (memory["max"] != self.memory_start["max"]
                or memory["oom_kill"] != self.memory_start["oom_kill"]
                or memory["oom"] != self.memory_start["oom"]
                or pids["max"] != self.pids_start["max"]
                or integer(read(self.fd, "memory.peak")) > self.budget["memory_bytes"]
                or integer(read(self.fd, "pids.peak")) > self.budget["processes"]):
            raise p.PolicyError("P4_CASE_RESOURCE_LIMIT_EVENT")
        if any(row["free_bytes"] < self.budget["free_bytes_reserve"]
               or row["free_inodes"] < self.budget["free_inode_reserve"] for row in self.minima):
            raise p.PolicyError("P4_CASE_CAPACITY_RESERVE_EXCEEDED")
        accounting = getattr(self, "accounting", None)
        if accounting is not None and filesystem_sampling:
            accounting.sample()

    def stop(self):
        # This is a fresh, exact, independently delegated case cgroup. Never
        # signal a stale PID or an arbitrary existing cgroup.
        self.stable()
        if self.whole_case:
            if self.child_populated():
                raise p.PolicyError("P4_CASE_RESOURCE_DRAIN_UNPROVEN")
            # The whole-case mode observes a transient systemd-delegated
            # parent.  The parent owns the collector itself, so it must not be
            # killed or removed by this helper; systemd reaps it with the
            # exact case unit after the collector exits.
            return
        if self.populated():
            write(self.fd, "cgroup.kill", "1")
        deadline = time.monotonic() + 5
        while self.populated():
            if time.monotonic() >= deadline:
                raise p.PolicyError("P4_CASE_RESOURCE_DRAIN_UNPROVEN")
            time.sleep(0.05)

    def observation(self):
        self.deadline_stable()
        # A read-only observer phase may suppress concurrent filesystem
        # enumeration, but its terminal observation must always include one
        # post-process accounting sample after the observer has exited.
        self.sample(accounting=True)
        memory = counters(read(self.fd, "memory.events"))
        pids = counters(read(self.fd, "pids.events"))
        cpu = counters(read(self.fd, "cpu.stat"))["usage_usec"] - self.cpu_start
        peak = integer(read(self.fd, "memory.peak"))
        processes = integer(read(self.fd, "pids.peak"))
        oom = memory["oom_kill"] - self.memory_start["oom_kill"]
        denied = pids["max"] - self.pids_start["max"]
        if min(cpu, oom, denied) < 0:
            raise p.PolicyError("P4_CASE_RESOURCE_COUNTER_INVALID")
        result = {"schema_version": VERSION, "scope_identity": p.digest(self.group),
                "cpu_usec": cpu, "peak_memory_bytes": peak, "peak_processes": processes,
                "oom_kills": oom, "process_limit_events": denied,
                "population_drained": not self.child_populated(), "capacity_samples": self.samples,
                "capacity_before": self.before, "capacity_minimum_sampled": self.minima,
                "coverage_status": ("complete_case_boundary" if self.whole_case
                                    else "delegated_child_processes_only"),
                "temporary_peak_bytes": None, "archive_restore_peak_bytes": None,
                "filesystem_peak_status": "unavailable_shared_filesystem",
                "memory_limit_bytes": self.budget["memory_bytes"],
                "process_limit": self.budget["processes"]}
        accounting_scope = getattr(self, "accounting", None)
        if accounting_scope is not None:
            accounting = accounting_scope.observation(resource_scope_identity=result["scope_identity"])
            peaks = accounting["peaks"]
            result.update({
                "schema_version": "pocketlab-lite.p4-case-resources/v3",
                "temporary_peak_bytes": peaks["temporary_bytes"],
                "staging_peak_bytes": peaks["staging_bytes"],
                "archive_restore_peak_bytes": peaks["archive_restore_bytes"],
                "aggregate_peak_bytes": peaks["aggregate_incremental_bytes"],
                "filesystem_peak_status": "bounded_local_filesystem_blocks_sampled",
                "accounting": accounting,
            })
        return result


def _proc_group_members(pgid):
    """Bounded observation of one process group; never scans user storage."""
    if pgid is None or pgid <= 0:
        return set(), {}
    members = set()
    stats = {}
    try:
        with os.scandir("/proc") as entries:
            for index, entry in enumerate(entries):
                if index >= 4096:
                    raise p.PolicyError("P4_STANDARD_PROCESS_OBSERVATION_LIMIT")
                if not entry.name.isdigit():
                    continue
                pid = int(entry.name)
                try:
                    raw = Path("/proc", entry.name, "stat").read_text(encoding="ascii")
                    closing = raw.rfind(")")
                    fields = raw[closing + 2:].split()
                    if len(fields) < 3 or int(fields[2]) != pgid:
                        continue
                    members.add(pid)
                    utime, stime = int(fields[11]), int(fields[12])
                    rss = 0
                    for line in Path("/proc", entry.name, "status").read_text(encoding="ascii").splitlines():
                        if line.startswith("VmRSS:"):
                            parts = line.split()
                            if len(parts) >= 2 and parts[1].isdigit():
                                rss = int(parts[1]) * 1024
                            break
                    stats[pid] = {"cpu_ticks": utime + stime, "rss_bytes": rss}
                except (OSError, UnicodeError, ValueError, IndexError):
                    continue
    except OSError:
        return set(), {}
    return members, stats


class StandardScope:
    """Managed process-group supervision for the capability-aware profile."""

    def __init__(self, parent, root_fd, output_fd, budget, accounting_scope, deadline):
        self.parent = parent
        self.root_fd = root_fd
        self.output_fd = output_fd
        self.budget = budget
        self.accounting = accounting_scope
        self.deadline = deadline
        self.whole_case = False
        self.filesystem_sampling = True
        self.pgid = None
        self.owner_pid = os.getpid()
        self.before = [capacity(root_fd), capacity(output_fd)]
        self.minima = [dict(row) for row in self.before]
        self.samples = 1
        self.peak_memory = 0
        self.peak_processes = 0
        self.peak_cpu_ticks = 0
        self.clock_ticks = os.sysconf(os.sysconf_names["SC_CLK_TCK"])
        if self.clock_ticks <= 0:
            raise p.PolicyError("P4_STANDARD_PROCESS_CLOCK_UNAVAILABLE")
        self.group = {"parent_pid": self.owner_pid, "workspace": identity(root_fd),
                      "output": identity(output_fd)}

    def _deadline(self):
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise p.PolicyError("P4_CASE_DEADLINE_EXCEEDED")

    def attach(self, pid):
        self._deadline()
        try:
            pgid = os.getpgid(pid)
        except OSError as exc:
            raise p.PolicyError("P4_STANDARD_PROCESS_GROUP_UNAVAILABLE") from exc
        if pgid <= 0 or pgid == os.getpgrp() or pgid == self.owner_pid:
            raise p.PolicyError("P4_STANDARD_PROCESS_GROUP_UNSAFE")
        self.pgid = pgid
        self.sample()

    def child_populated(self):
        members, _ = _proc_group_members(self.pgid)
        return bool(members - {self.owner_pid})

    def sample(self, *, accounting=None):
        self._deadline()
        self.samples += 1
        for old, new in zip(self.minima, (capacity(self.root_fd), capacity(self.output_fd))):
            if old["filesystem_identity"] != new["filesystem_identity"]:
                raise p.PolicyError("P4_CASE_RESOURCE_CAPACITY_CHANGED")
            for key in ("free_bytes", "free_inodes"):
                old[key] = min(old[key], new[key])
        members, stats = _proc_group_members(self.pgid)
        self.peak_processes = max(self.peak_processes, len(members))
        self.peak_memory = max(self.peak_memory,
                               sum(row["rss_bytes"] for row in stats.values()))
        self.peak_cpu_ticks = max(self.peak_cpu_ticks,
                                  sum(row["cpu_ticks"] for row in stats.values()))
        if any(row["free_bytes"] < self.budget["free_bytes_reserve"]
               or row["free_inodes"] < self.budget["free_inode_reserve"] for row in self.minima):
            raise p.PolicyError("P4_CASE_CAPACITY_RESERVE_EXCEEDED")
        accounting = getattr(self, "accounting", None)
        if accounting is not None:
            if getattr(self, "filesystem_sampling", True):
                accounting.sample()

    def stop(self):
        if self.pgid is None or self.pgid == os.getpgrp():
            return
        if self.child_populated():
            try:
                os.killpg(self.pgid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            except OSError as exc:
                raise p.PolicyError("P4_STANDARD_PROCESS_GROUP_STOP_FAILED") from exc
        deadline = time.monotonic() + 5
        while self.child_populated():
            if time.monotonic() >= deadline:
                raise p.PolicyError("P4_STANDARD_PROCESS_GROUP_DRAIN_UNPROVEN")
            time.sleep(0.05)

    def observation(self):
        self.sample(accounting=True)
        result = {
            "schema_version": VERSION,
            "scope_identity": p.digest(self.group),
            "cpu_usec": int(self.peak_cpu_ticks * 1_000_000 / self.clock_ticks),
            "peak_memory_bytes": self.peak_memory,
            "peak_processes": self.peak_processes,
            "oom_kills": 0,
            "process_limit_events": 0,
            "population_drained": not self.child_populated(),
            "capacity_samples": self.samples,
            "capacity_before": self.before,
            "capacity_minimum_sampled": self.minima,
            "temporary_peak_bytes": None,
            "archive_restore_peak_bytes": None,
            "filesystem_peak_status": "unavailable_shared_filesystem",
            "memory_limit_bytes": self.budget["memory_bytes"],
            "process_limit": self.budget["processes"],
            "coverage_status": "managed_process_group_observed",
            "service_enforcement_status": "sampled_process_group_no_kernel_limit",
            "kernel_enforced": False,
        }
        accounting_scope = getattr(self, "accounting", None)
        if accounting_scope is not None:
            accounting = accounting_scope.observation(resource_scope_identity=result["scope_identity"])
            peaks = accounting["peaks"]
            result.update({
                "schema_version": "pocketlab-lite.p4-case-resources/v3",
                "temporary_peak_bytes": peaks["temporary_bytes"],
                "staging_peak_bytes": peaks["staging_bytes"],
                "archive_restore_peak_bytes": peaks["archive_restore_bytes"],
                "aggregate_peak_bytes": peaks["aggregate_incremental_bytes"],
                "filesystem_peak_status": "bounded_local_filesystem_blocks_sampled",
                "accounting": accounting,
            })
        return result


@contextmanager
def scope(path, expected, budget, root, output, accounting_scope=None,
          deadline=None, *, whole_case=False, initial_state=None):
    path = Path(path)
    if sys.platform != "linux" or not path.is_absolute() or path == CGROUP or not path.is_relative_to(CGROUP):
        raise p.PolicyError("P4_CASE_RESOURCE_DELEGATION_REQUIRED")
    with absolute_dir(CGROUP) as mount, absolute_dir(path.parent) as parent, absolute_dir(path) as selected, absolute_dir(root) as root_fd, absolute_dir(output) as output_fd:
        same_mount(parent, mount)
        if parent_binding(path, selected) != expected or read(selected, "cgroup.type") != "domain":
            raise p.PolicyError("P4_CASE_RESOURCE_DELEGATION_CHANGED")
        controllers = set(read(selected, "cgroup.controllers").split())
        if whole_case:
            if not {"cpu", "memory", "pids"} <= controllers:
                raise p.PolicyError("P4_CASE_RESOURCE_CONTROLLERS_UNAVAILABLE")
            if set(read(selected, "cgroup.procs").split()) != {str(os.getpid())}:
                raise p.PolicyError("P4_CASE_RESOURCE_WHOLE_CASE_OWNER_REQUIRED")
            for key, value in (("memory.max", budget["memory_bytes"]),
                               ("memory.swap.max", 0), ("pids.max", budget["processes"])):
                write(selected, key, value)
                if integer(read(selected, key)) != value:
                    raise p.PolicyError("P4_CASE_RESOURCE_LIMIT_CHANGED")
            integer(read(selected, "memory.peak"))
            integer(read(selected, "pids.peak"))
            item = Scope(parent, selected, path.name, budget, root_fd, output_fd,
                         accounting_scope, deadline, whole_case=True,
                         initial_state=initial_state)
            item.limits_stable()
            item.sample()
            try:
                yield item
            finally:
                item.stop()
            return
        # The ordinary mode creates a new child and never adopts a pre-existing
        # developer or service cgroup.
        parent = selected
        if read(parent, "cgroup.type") != "domain":
            raise p.PolicyError("P4_CASE_RESOURCE_DELEGATION_CHANGED")
        if not {"cpu", "memory", "pids"} <= set(read(parent, "cgroup.subtree_control").split()):
            raise p.PolicyError("P4_CASE_RESOURCE_CONTROLLERS_UNAVAILABLE")
        name = "pocketlab-p4-case-" + uuid.uuid4().hex
        os.mkdir(name, mode=0o700, dir_fd=parent)
        group = None
        try:
            with relative_dir(parent, name) as fd:
                group = identity(fd)
                # Limits must be established and read back before any attach.
                for key, value in (("memory.max", budget["memory_bytes"]),
                                   ("memory.swap.max", 0), ("pids.max", budget["processes"])):
                    write(fd, key, value)
                    if integer(read(fd, key)) != value:
                        raise p.PolicyError("P4_CASE_RESOURCE_LIMIT_CHANGED")
                # Require actual aggregate high-water counters, not per-process RSS.
                integer(read(fd, "memory.peak"))
                integer(read(fd, "pids.peak"))
                item = Scope(parent, fd, name, budget, root_fd, output_fd,
                             accounting_scope, deadline)
                item.sample()
                try:
                    yield item
                finally:
                    item.stop()
        finally:
            # Never recursively delete a cgroup; preserve unexpected children
            # or a replaced group for the independent administrator.
            if group is not None:
                with relative_dir(parent, name) as fd:
                    if identity(fd) != group:
                        raise p.PolicyError("P4_CASE_RESOURCE_SCOPE_CHANGED")
                os.rmdir(name, dir_fd=parent)


@contextmanager
def standard_scope(root, output, budget, accounting_scope=None, deadline=None):
    """Use process-group supervision when delegated cgroups are unavailable."""
    with absolute_dir(root) as root_fd, absolute_dir(output) as output_fd:
        item = StandardScope(Path(root), root_fd, output_fd, budget,
                             accounting_scope, deadline)
        item.sample()
        try:
            yield item
        finally:
            item.stop()


def prepare_whole_case(path, expected, budget, root, output):
    """Establish and snapshot a delegated whole-case boundary before setup.

    The collector already owns the reviewed delegated cgroup when it enters
    this function.  Limits and baseline counters are established before
    qualification context, allocation, producer and observer preparation so
    those phases consume the same resource interval as the lifecycle itself.
    The descriptor is deliberately closed; ``scope`` reopens the exact group
    and verifies the returned identity before using the snapshot.
    """
    path = Path(path)
    if (sys.platform != "linux" or not path.is_absolute()
            or path == CGROUP or not path.is_relative_to(CGROUP)):
        raise p.PolicyError("P4_CASE_RESOURCE_DELEGATION_REQUIRED")
    with (absolute_dir(CGROUP) as mount,
          absolute_dir(path.parent) as parent,
          absolute_dir(path) as selected,
          absolute_dir(root) as root_fd,
          absolute_dir(output) as output_fd):
        same_mount(parent, mount)
        if (parent_binding(path, selected) != expected
                or read(selected, "cgroup.type") != "domain"):
            raise p.PolicyError("P4_CASE_RESOURCE_DELEGATION_CHANGED")
        if not {"cpu", "memory", "pids"} <= set(read(selected, "cgroup.controllers").split()):
            raise p.PolicyError("P4_CASE_RESOURCE_CONTROLLERS_UNAVAILABLE")
        if set(read(selected, "cgroup.procs").split()) != {str(os.getpid())}:
            raise p.PolicyError("P4_CASE_RESOURCE_WHOLE_CASE_OWNER_REQUIRED")
        for key, value in (("memory.max", budget["memory_bytes"]),
                           ("memory.swap.max", 0), ("pids.max", budget["processes"])):
            write(selected, key, value)
            if integer(read(selected, key)) != value:
                raise p.PolicyError("P4_CASE_RESOURCE_LIMIT_CHANGED")
        return {
            "group": identity(selected),
            "owner_pid": os.getpid(),
            "before": [capacity(root_fd), capacity(output_fd)],
            "cpu_start": counters(read(selected, "cpu.stat"))["usage_usec"],
            "memory_start": counters(read(selected, "memory.events")),
            "pids_start": counters(read(selected, "pids.events")),
        }


def gated(argv):
    # The collector passes only the already admitted source-owned command.
    # No lifecycle authority exists in this bootstrap.
    gate = int(argv[0])
    try:
        if os.read(gate, 1) != b"S":
            return 125
    finally:
        os.close(gate)
    os.execvpe(argv[1], argv[1:], os.environ)


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] != "--gated":
        raise SystemExit(125)
    raise SystemExit(gated(sys.argv[2:]))
