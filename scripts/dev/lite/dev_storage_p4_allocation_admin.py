#!/usr/bin/env python3
"""Narrow WSL administrator boundary for the Q8-003 allocation service.

The ordinary qualification process remains unprivileged.  This module is
invoked through the repository's existing ``wsl.exe -u root`` C3 boundary only
for the exact Q8-003 run-scoped actions which cannot be performed by the
executor: a disposable service identity, private service state, a fresh FUSE
mount, service-key custody and restoration of the temporary FUSE policy.

It is deliberately not a general root runner.  The root entry point accepts
only a reviewed Q8-003 request, copies the exact source-owned module/contract
trees into a read-only run snapshot, starts the existing allocation service as
the disposable non-root service identity, and records a bounded control
manifest.  The executor receives only the public allocation descriptor.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import pwd
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid


SCHEMA = "pocketlab-lite.p4-q8-003-allocation-admin/v1"
CLEANUP_SCHEMA = "pocketlab-lite.p4-q8-003-allocation-cleanup/v1"
RUNS_ROOT = Path("/var/lib/p4q8/runs")
FUSE_CONF = Path("/etc/fuse.conf")
SERVICE_PREFIX = "plp4s"
GROUP_PREFIX = "plp4g"
CASE = "Q8-003"
REPOSITORY = "dexter-lab-ctrl/pocket-lab-lite"
BRANCH = "feat/dev-storage-p4-producer-integration"
REVIEW_FIELDS = {
    "repository", "branch", "source_head", "source_tree", "workspace",
    "contracts_digest", "qualification_run_id", "executor_id", "producer_id",
    "artifact_class", "capabilities", "profile_id",
}
OPTIONAL_REVIEW_FIELDS = {"standard_reservation_journal"}


class AllocationAdminError(RuntimeError):
    """A bounded administrator action failed closed."""


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode()


def _digest(value):
    return hashlib.sha256(_canonical(value)).hexdigest()


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json(path, value, *, owner=None):
    path = Path(path)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise AllocationAdminError("P4_Q8_ALLOCATION_OUTPUT_CONFLICT")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        os.write(fd, _canonical(value) + b"\n")
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(path, 0o600)
    if owner is not None:
        os.chown(path, owner[0], owner[1])
    return path


def _read_json(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 256 * 1024:
        raise AllocationAdminError("P4_Q8_ALLOCATION_METADATA_INVALID")
    try:
        value = json.loads(path.read_bytes())
    except (OSError, ValueError, TypeError) as exc:
        raise AllocationAdminError("P4_Q8_ALLOCATION_METADATA_INVALID") from exc
    if not isinstance(value, dict):
        raise AllocationAdminError("P4_Q8_ALLOCATION_METADATA_INVALID")
    return value


def _run(argv, *, cwd=None, env=None, timeout=30, check=True):
    result = subprocess.run([str(item) for item in argv], cwd=cwd, env=env,
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, timeout=timeout,
                            check=False)
    if check and result.returncode:
        raise AllocationAdminError("P4_Q8_ALLOCATION_ADMIN_COMMAND_FAILED")
    return result


def _hex(value, length):
    return isinstance(value, str) and len(value) == length and all(
        char in "0123456789abcdef" for char in value)


def _run_id(value):
    if not _hex(value, 32):
        raise AllocationAdminError("P4_Q8_ALLOCATION_RUN_ID_INVALID")
    return value


def _owned_path(path, parent):
    path = Path(path)
    parent = Path(parent)
    if (not path.is_absolute() or path.is_symlink() or ".." in path.parts
            or not path.is_relative_to(parent)):
        raise AllocationAdminError("P4_Q8_ALLOCATION_PATH_INVALID")
    return path


def _require_root():
    if os.geteuid() != 0:
        raise AllocationAdminError("P4_Q8_ALLOCATION_ROOT_ADMIN_REQUIRED")


def _source_identity(source_root):
    source_root = Path(source_root).resolve()
    if source_root.is_symlink() or not source_root.is_dir() or not (source_root / ".git").exists():
        raise AllocationAdminError("P4_Q8_ALLOCATION_SOURCE_INVALID")
    result = _run(["git", "-c", "safe.directory=" + str(source_root), "-C", str(source_root),
                   "status", "--porcelain", "--untracked-files=normal"])
    if result.stdout.strip():
        raise AllocationAdminError("P4_Q8_ALLOCATION_SOURCE_NOT_CLEAN")
    head = _run(["git", "-c", "safe.directory=" + str(source_root), "-C", str(source_root),
                 "rev-parse", "HEAD"]).stdout.strip()
    tree = _run(["git", "-c", "safe.directory=" + str(source_root), "-C", str(source_root),
                 "rev-parse", "HEAD^{tree}"]).stdout.strip()
    if not _hex(head, 40) or not _hex(tree, 40):
        raise AllocationAdminError("P4_Q8_ALLOCATION_SOURCE_IDENTITY_INVALID")
    return head, tree


def _review(path, *, run_id, source_head, source_tree, executor_id):
    value = _read_json(path)
    if (not set(value).issuperset(REVIEW_FIELDS)
            or not set(value).issubset(REVIEW_FIELDS | OPTIONAL_REVIEW_FIELDS)
            or value.get("repository") != REPOSITORY
            or value.get("branch") != BRANCH
            or value.get("qualification_run_id") != run_id
            or value.get("source_head") != source_head
            or value.get("source_tree") != source_tree
            or value.get("executor_id") != executor_id
            or not _hex(value.get("executor_id"), 64)
            or value.get("producer_id") != "pocketlab-lite.docs-playwright"
            or value.get("artifact_class") != "deterministic-completion-summary"
            or value.get("profile_id") != "p4-small-completion-summary/v1"
            or value.get("capabilities") != ["archive", "recover"]):
        raise AllocationAdminError("P4_Q8_ALLOCATION_REVIEW_INVALID")
    return value


def _scope(review):
    value = {key: review[key] for key in (
        "qualification_run_id", "source_head", "source_tree", "workspace",
        "executor_id", "producer_id", "artifact_class", "capabilities", "profile_id")}
    value["case_id"] = CASE
    return value


def _mkdir(path, mode, *, uid=0, gid=0):
    path = Path(path)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise AllocationAdminError("P4_Q8_ALLOCATION_DIRECTORY_CONFLICT")
    path.mkdir(mode=mode)
    os.chmod(path, mode)
    os.chown(path, uid, gid)
    return path


def _policy_prepare(run_root, run_id):
    if FUSE_CONF.is_symlink() or not FUSE_CONF.is_file():
        raise AllocationAdminError("P4_Q8_FUSE_POLICY_UNAVAILABLE")
    original = FUSE_CONF.read_bytes()
    original_stat = FUSE_CONF.stat()
    original_digest = hashlib.sha256(original).hexdigest()
    lines = original.splitlines(keepends=True)
    active = any(line.strip() == b"user_allow_other" for line in lines)
    changed = False
    modified = original
    if not active:
        replaced = False
        updated = []
        for line in lines:
            if line.strip() in {b"#user_allow_other", b"# user_allow_other"} and not replaced:
                ending = b"\n" if line.endswith(b"\n") else b""
                updated.append(b"user_allow_other" + ending)
                replaced = True
            else:
                updated.append(line)
        if not replaced:
            if updated and not updated[-1].endswith(b"\n"):
                updated.append(b"\n")
            updated.append(b"user_allow_other\n")
        modified = b"".join(updated)
        changed = modified != original
        backup = run_root / "fuse.conf.original"
        _write_bytes(backup, original, 0o600, uid=0, gid=0)
        temp = FUSE_CONF.parent / (".fuse.conf.p4-" + run_id + ".partial")
        if temp.exists() or temp.is_symlink():
            raise AllocationAdminError("P4_Q8_FUSE_POLICY_TEMP_CONFLICT")
        _write_bytes(temp, modified, stat.S_IMODE(original_stat.st_mode),
                     uid=original_stat.st_uid, gid=original_stat.st_gid)
        os.replace(temp, FUSE_CONF)
        os.chmod(FUSE_CONF, stat.S_IMODE(original_stat.st_mode))
        os.chown(FUSE_CONF, original_stat.st_uid, original_stat.st_gid)
    return {
        "path": str(FUSE_CONF), "changed": changed,
        "original_sha256": original_digest,
        "modified_sha256": hashlib.sha256(modified).hexdigest(),
        "original_mode": stat.S_IMODE(original_stat.st_mode),
        "original_uid": original_stat.st_uid, "original_gid": original_stat.st_gid,
        "original_backup": str(run_root / "fuse.conf.original") if changed else None,
    }


def _write_bytes(path, data, mode, *, uid, gid):
    path = Path(path)
    if path.exists() or path.is_symlink() or not path.parent.is_dir():
        raise AllocationAdminError("P4_Q8_ALLOCATION_OUTPUT_CONFLICT")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(path, mode)
    os.chown(path, uid, gid)


def _restore_policy(policy):
    if not policy.get("changed"):
        return {"restored": True, "changed": False}
    current = FUSE_CONF.read_bytes()
    current_digest = hashlib.sha256(current).hexdigest()
    if current_digest != policy["modified_sha256"]:
        return {"restored": False, "changed": True,
                "reason": "P4_Q8_FUSE_POLICY_CHANGED_AFTER_PROVISION"}
    backup = Path(policy["original_backup"])
    if backup.is_symlink() or not backup.is_file() or _sha256(backup) != policy["original_sha256"]:
        return {"restored": False, "changed": True,
                "reason": "P4_Q8_FUSE_POLICY_BACKUP_INVALID"}
    temp = FUSE_CONF.parent / (".fuse.conf.p4-restore-" + uuid.uuid4().hex + ".partial")
    _write_bytes(temp, backup.read_bytes(), policy["original_mode"],
                 uid=policy["original_uid"], gid=policy["original_gid"])
    os.replace(temp, FUSE_CONF)
    os.chmod(FUSE_CONF, policy["original_mode"])
    os.chown(FUSE_CONF, policy["original_uid"], policy["original_gid"])
    return {"restored": True, "changed": True}


def _copy_reviewed_source(source_root, reviewed_root, source_head):
    if reviewed_root.exists() or reviewed_root.is_symlink():
        raise AllocationAdminError("P4_Q8_ALLOCATION_SOURCE_SNAPSHOT_CONFLICT")
    reviewed_root.mkdir(mode=0o755)
    for relative in ("scripts/dev/lite", "contracts/dev-storage"):
        source = Path(source_root) / relative
        target = reviewed_root / relative
        if source.is_symlink() or not source.is_dir():
            raise AllocationAdminError("P4_Q8_ALLOCATION_SOURCE_SNAPSHOT_INVALID")
        shutil.copytree(source, target, symlinks=False)
    for directory, dirs, files in os.walk(reviewed_root):
        os.chown(directory, 0, 0)
        os.chmod(directory, 0o755)
        for name in files:
            item = Path(directory) / name
            if item.is_symlink():
                raise AllocationAdminError("P4_Q8_ALLOCATION_SOURCE_SYMLINK")
            os.chown(item, 0, 0)
            os.chmod(item, 0o555 if item.suffix == ".py" else 0o444)
    marker = reviewed_root / "source-identity.json"
    _write_json(marker, {"head": source_head}, owner=(0, 0))
    os.chmod(marker, 0o444)
    return reviewed_root


def _account_names(run_id):
    return GROUP_PREFIX + run_id[:10], SERVICE_PREFIX + run_id[:10]


def _ensure_no_account_collision(group_name, service_name):
    if group_name in {row.gr_name for row in __import__("grp").getgrall()}:
        raise AllocationAdminError("P4_Q8_ALLOCATION_IDENTITY_COLLISION")
    if service_name in {row.pw_name for row in pwd.getpwall()}:
        raise AllocationAdminError("P4_Q8_ALLOCATION_IDENTITY_COLLISION")


def _create_identity(group_name, service_name):
    _run(["groupadd", "--system", group_name])
    try:
        _run(["useradd", "--system", "--no-create-home", "--home-dir", "/nonexistent",
              "--shell", "/usr/sbin/nologin", "--gid", group_name, service_name])
    except BaseException:
        _run(["groupdel", group_name], check=False)
        raise
    service = pwd.getpwnam(service_name)
    if service.pw_uid == 0 or service.pw_gid == 0:
        raise AllocationAdminError("P4_Q8_ALLOCATION_IDENTITY_INVALID")
    return service.pw_uid, service.pw_gid


def _remove_identity(group_name, service_name):
    result = {"user_removed": False, "group_removed": False}
    if service_name:
        probe = _run(["pgrep", "-u", service_name], check=False)
        if probe.returncode == 0 and probe.stdout.strip():
            return result | {"blocked": "P4_Q8_ALLOCATION_SERVICE_PROCESS_REMAINS"}
        result["user_removed"] = _run(["userdel", service_name], check=False).returncode == 0
    if group_name:
        result["group_removed"] = _run(["groupdel", group_name], check=False).returncode == 0
    return result


def _proc_start_time(pid):
    try:
        fields = Path("/proc") .joinpath(str(pid), "stat").read_text().split()
        return int(fields[21])
    except (OSError, ValueError, IndexError):
        return None


def _proc_uid_parent_command(pid):
    try:
        status = Path("/proc").joinpath(str(pid), "status").read_text(errors="replace")
        uid_line = next(line for line in status.splitlines() if line.startswith("Uid:"))
        ppid_line = next(line for line in status.splitlines() if line.startswith("PPid:"))
        command = Path("/proc").joinpath(str(pid), "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
        return int(uid_line.split()[1]), int(ppid_line.split()[1]), command
    except (OSError, ValueError, StopIteration, UnicodeError):
        return None


def _service_child(parent_pid, service_uid, script):
    for item in Path("/proc").iterdir():
        if not item.name.isdigit():
            continue
        observed = _proc_uid_parent_command(int(item.name))
        if observed is None:
            continue
        uid, ppid, command = observed
        if uid == service_uid and ppid == parent_pid and script in command:
            return int(item.name)
    return None


def _terminate_group(pgid):
    try:
        os.killpg(int(pgid), signal.SIGTERM)
    except (OSError, ValueError):
        return
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        try:
            os.killpg(int(pgid), 0)
        except OSError:
            return
        time.sleep(0.1)
    try:
        os.killpg(int(pgid), signal.SIGKILL)
    except OSError:
        pass


def _mount_type(path):
    result = _run(["findmnt", "-T", str(path), "-o", "FSTYPE", "-n"], check=False)
    return result.stdout.strip()


def _start_service(source_snapshot, service_name, state, mount, socket_path, key, scope,
                   executor_uid, executor_gid, log):
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent",
           "PYTHONPATH": str(source_snapshot / "scripts/dev/lite"),
           "LANG": "C", "LC_ALL": "C"}
    command = ["/usr/sbin/runuser", "-u", service_name, "--", "/usr/bin/python3",
               str(source_snapshot / "scripts/dev/lite/dev_storage_allocation.py"),
               "--state", state, "--mount", mount, "--socket", socket_path,
               "--key", key, "--scope", scope, "--uid", str(executor_uid),
               "--gid", str(executor_gid)]
    with Path(log).open("ab", buffering=0) as stream:
        process = subprocess.Popen(command, cwd=source_snapshot, env=env,
                                   stdin=subprocess.DEVNULL, stdout=stream,
                                   stderr=stream, start_new_session=True,
                                   close_fds=True)
    try:
        started = time.monotonic()
        service_uid = pwd.getpwnam(service_name).pw_uid
        child_pid = None
        while time.monotonic() - started < 30:
            if process.poll() is not None:
                raise AllocationAdminError("P4_Q8_ALLOCATION_SERVICE_START_FAILED")
            child_pid = _service_child(process.pid, service_uid, "dev_storage_allocation.py")
            if (child_pid is not None and Path(socket_path).exists()
                    and _mount_type(mount) == "fuse.pocketlab-p4-accounting"):
                break
            time.sleep(0.1)
        if child_pid is None:
            raise AllocationAdminError("P4_Q8_ALLOCATION_SERVICE_UID_INVALID")
        if _mount_type(mount) != "fuse.pocketlab-p4-accounting":
            raise AllocationAdminError("P4_Q8_ALLOCATION_SERVICE_MOUNT_TIMEOUT")
        return {"pid": child_pid, "wrapper_pid": process.pid,
                "pgid": os.getpgid(process.pid), "start_time": _proc_start_time(child_pid),
                "wrapper_start_time": _proc_start_time(process.pid), "service": service_name}
    except BaseException:
        _terminate_group(os.getpgid(process.pid))
        try:
            _run(["fusermount3", "-u", str(mount)], check=False)
        except BaseException:
            pass
        raise


def _read_control(run_root):
    control = Path(run_root) / "control.json"
    value = _read_json(control)
    if value.get("schema_version") != SCHEMA or value.get("case_id") != CASE:
        raise AllocationAdminError("P4_Q8_ALLOCATION_CONTROL_INVALID")
    if Path(value.get("run_root", "")).resolve() != Path(run_root).resolve():
        raise AllocationAdminError("P4_Q8_ALLOCATION_CONTROL_INVALID")
    return value


def provision(args):
    _require_root()
    run_id = _run_id(args.run_id)
    source_root = Path(args.source_root).resolve()
    source_head, source_tree = _source_identity(source_root)
    if (source_head, source_tree) != (args.source_head, args.source_tree):
        raise AllocationAdminError("P4_Q8_ALLOCATION_SOURCE_IDENTITY_CHANGED")
    if args.executor_uid <= 0 or args.executor_gid <= 0:
        raise AllocationAdminError("P4_Q8_ALLOCATION_EXECUTOR_INVALID")
    review = _review(args.review, run_id=run_id, source_head=source_head,
                     source_tree=source_tree, executor_id=args.executor_id)
    scope = _scope(review)
    if args.workspace != review["workspace"]:
        raise AllocationAdminError("P4_Q8_ALLOCATION_WORKSPACE_CHANGED")
    run_root = RUNS_ROOT / run_id
    if run_root.exists() or run_root.is_symlink():
        raise AllocationAdminError("P4_Q8_ALLOCATION_RUN_CONFLICT")
    RUNS_ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)
    os.chmod(RUNS_ROOT, 0o755)
    os.chown(RUNS_ROOT, 0, 0)
    run_root.mkdir(mode=0o755)
    os.chown(run_root, 0, 0)
    group_name, service_name = _account_names(run_id)
    service_uid = service_gid = None
    process = None
    policy = None
    try:
        policy = _policy_prepare(run_root, run_id)
        service_uid, service_gid = _create_identity(group_name, service_name)
        service_root = _mkdir(run_root / "service", 0o755, uid=service_uid, gid=service_gid)
        state = _mkdir(service_root / "state", 0o700, uid=service_uid, gid=service_gid)
        mount = _mkdir(service_root / "mount", 0o755, uid=service_uid, gid=service_gid)
        socket_dir = _mkdir(service_root / "socket", 0o755, uid=service_uid, gid=service_gid)
        key_dir = _mkdir(service_root / "key", 0o700, uid=service_uid, gid=service_gid)
        scope_path = service_root / "scope.json"
        _write_json(scope_path, scope, owner=(service_uid, service_gid))
        os.chmod(scope_path, 0o644)
        key_path = key_dir / "allocation.key"
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        key = Ed25519PrivateKey.generate()
        raw = key.private_bytes_raw()
        _write_bytes(key_path, raw, 0o600, uid=service_uid, gid=service_gid)
        public_key = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
        reviewed_source = _copy_reviewed_source(source_root, run_root / "reviewed-source", source_head)
        log = service_root / "service.log"
        _write_bytes(log, b"", 0o600, uid=service_uid, gid=service_gid)
        process = _start_service(reviewed_source, service_name, state, mount,
                                  socket_dir / "allocation.sock", key_path, scope_path,
                                  args.executor_uid, args.executor_gid, log)
        control = {
            "schema_version": SCHEMA, "case_id": CASE, "run_id": run_id,
            "run_root": str(run_root), "source_root": str(source_root),
            "reviewed_source": str(reviewed_source), "source": {"head": source_head, "tree": source_tree},
            "scope_digest": _digest(scope), "review_digest": _digest(review),
            "executor_uid": args.executor_uid, "executor_gid": args.executor_gid,
            "service_uid": service_uid, "service_gid": service_gid,
            "service_name": service_name, "group_name": group_name,
            "service_root": str(service_root), "state": str(state), "mount": str(mount),
            "socket": str(socket_dir / "allocation.sock"), "scope": str(scope_path),
            "key": str(key_path), "public_key": public_key, "service_process": process,
            "fuse_policy": policy, "created_at": time.time(),
        }
        _write_json(run_root / "control.json", control, owner=(0, 0))
        descriptor = {"mount": str(mount), "socket": str(socket_dir / "allocation.sock"),
                      "public_key": public_key}
        result = {
            "schema_version": SCHEMA, "status": "READY", "case_id": CASE,
            "run_id": run_id, "source": control["source"], "scope_digest": control["scope_digest"],
            "review_digest": control["review_digest"], "executor_uid": args.executor_uid,
            "executor_gid": args.executor_gid, "service_uid": service_uid, "service_gid": service_gid,
            "service_identity": service_name, "allocation": descriptor,
            "mount_type": _mount_type(mount), "service_process": process,
            "fuse_policy": {key: value for key, value in policy.items() if key != "original_backup"},
            "host_backing_allocation_measured": False,
            "execution_authorization": False, "operational_trust": False,
            "control_root": str(run_root),
        }
        _write_json(args.output, result, owner=(args.executor_uid, args.executor_gid))
        return result
    except BaseException:
        if process is not None:
            try:
                os.killpg(process["pgid"], signal.SIGTERM)
            except OSError:
                pass
        if policy is not None:
            try:
                _restore_policy(policy)
            except BaseException:
                pass
        if service_name and service_uid is not None:
            _remove_identity(group_name, service_name)
        raise


def stop(args):
    _require_root()
    control = _read_control(args.run_root)
    process = control["service_process"]
    pid, pgid = int(process["pid"]), int(process["pgid"])
    start_time = process.get("start_time")
    wrapper_pid = int(process.get("wrapper_pid", 0))
    wrapper_start_time = process.get("wrapper_start_time")
    if _proc_start_time(pid) not in {None, start_time}:
        raise AllocationAdminError("P4_Q8_ALLOCATION_PID_REUSED")
    if wrapper_pid and _proc_start_time(wrapper_pid) not in {None, wrapper_start_time}:
        raise AllocationAdminError("P4_Q8_ALLOCATION_WRAPPER_PID_REUSED")
    service_alive = _proc_start_time(pid) == start_time
    wrapper_alive = wrapper_pid and _proc_start_time(wrapper_pid) == wrapper_start_time
    if service_alive or wrapper_alive:
        _terminate_group(pgid)
    mount = Path(control["mount"])
    if _mount_type(mount) == "fuse.pocketlab-p4-accounting":
        _run(["fusermount3", "-u", str(mount)])
    if _mount_type(mount) == "fuse.pocketlab-p4-accounting":
        raise AllocationAdminError("P4_Q8_ALLOCATION_MOUNT_REMAINS")
    identity_result = _remove_identity(control["group_name"], control["service_name"])
    if identity_result.get("blocked"):
        raise AllocationAdminError(identity_result["blocked"])
    policy_result = _restore_policy(control["fuse_policy"])
    cleanup = {"schema_version": CLEANUP_SCHEMA, "status": "CLEANED",
               "run_id": control["run_id"], "case_id": CASE,
               "service_stopped": True, "mount_unmounted": True,
               "identity": identity_result, "fuse_policy": policy_result,
               "execution_authorization": False, "operational_trust": False}
    _write_json(args.output, cleanup, owner=(control["executor_uid"], control["executor_gid"]))
    run_root = Path(control["run_root"])
    if run_root != Path(args.run_root).resolve() or not run_root.is_relative_to(RUNS_ROOT):
        raise AllocationAdminError("P4_Q8_ALLOCATION_CLEANUP_ROOT_INVALID")
    if run_root.is_symlink() or not run_root.is_dir():
        raise AllocationAdminError("P4_Q8_ALLOCATION_CLEANUP_ROOT_INVALID")
    shutil.rmtree(run_root)
    return cleanup


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    provision_parser = sub.add_parser("provision")
    provision_parser.add_argument("--source-root", type=Path, required=True)
    provision_parser.add_argument("--run-id", required=True)
    provision_parser.add_argument("--source-head", required=True)
    provision_parser.add_argument("--source-tree", required=True)
    provision_parser.add_argument("--workspace", required=True)
    provision_parser.add_argument("--executor-id", required=True)
    provision_parser.add_argument("--executor-uid", type=int, required=True)
    provision_parser.add_argument("--executor-gid", type=int, required=True)
    provision_parser.add_argument("--review", type=Path, required=True)
    provision_parser.add_argument("--output", type=Path, required=True)
    stop_parser = sub.add_parser("stop")
    stop_parser.add_argument("--run-root", type=Path, required=True)
    stop_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = provision(args) if args.command == "provision" else stop(args)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    except (AllocationAdminError, OSError, ValueError, KeyError, TypeError,
            subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("P4 Q8-003 allocation administration blocked: "
              + type(exc).__name__ + ":" + str(exc)[:160], file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
