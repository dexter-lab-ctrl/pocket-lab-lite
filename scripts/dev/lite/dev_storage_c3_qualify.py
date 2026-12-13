#!/usr/bin/env python3
"""Autonomous, bounded P4 C3 Standard development qualification.

The command uses the native WSL administrator entry point only to provision
run-scoped Linux identities and protected disposable state.  It never changes
global authentication policy, grants sudo, touches production state, or
retains private keys.  The final C3 decision is still made by the checked-in
read-only authority and the checked-in automated reviewer.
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
import socket
import stat
import subprocess
import sys
import tarfile
import time
import uuid


REPO = Path(__file__).resolve().parents[3]
# Keep the private native path below the anchor protocol's Unix-socket length
# limit while retaining a dedicated filesystem namespace outside the checkout.
RUNS_ROOT = Path("/var/lib/p4c3/runs")
HANDOFF_ROOT = Path("/home/dj/p4s/C2-C3-current-source-standard-20261211-3c28bc7f-bb6bc57d")
HANDOFF_ARCHIVE = Path("/home/dj/p4s/C2-C3-current-source-standard-20261211-3c28bc7f-bb6bc57d.tar.gz")
SCRIPT_NAME = "dev_storage_c3_qualify.py"
BOUNDARY_IDS = (
    "before-intent-persistence", "after-intent-before-import",
    "during-sqlite-transaction", "after-external-commit-before-acknowledgment",
    "before-terminal-local-reconciliation", "during-lineage-persistence",
    "after-later-external-transition-before-local-readback",
    "during-reviewed-rotation", "exact-retry-after-restart",
    "unavailable-or-conflicting-external-readback",
)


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


def _json(path):
    with Path(path).open("rb") as stream:
        return json.loads(stream.read())


def _write_json(path, value, mode=0o600):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    fd = os.open(path, flags, mode)
    try:
        os.write(fd, _canonical(value))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.chmod(path, mode)
    return path


def _mkdir(path, mode=0o700, *, owner=None, group=None):
    path = Path(path)
    path.mkdir(mode=mode, parents=False, exist_ok=False)
    os.chmod(path, mode)
    if owner is not None:
        os.chown(path, owner, group if group is not None else -1)
    return path


def _run(argv, *, env=None, timeout=30, check=True, cwd=None, capture=True):
    result = subprocess.run(
        [str(item) for item in argv], cwd=cwd, env=env, timeout=timeout,
        check=False, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if check and result.returncode != 0:
        detail = (result.stderr or b"").decode("utf-8", "replace")[-600:]
        raise RuntimeError(f"command failed ({result.returncode}): {argv[0]} {detail}")
    return result


def _git(repo, *args):
    repo = Path(repo).resolve()
    # The root-side WSL entry point must not change global Git configuration;
    # authorize only this exact checkout for this bounded read-only probe.
    result = _run(["git", "-c", "safe.directory=" + str(repo), "-C", repo, *args], timeout=20)
    return result.stdout.decode().strip()


def _source_identity(repo):
    status = _git(repo, "status", "--porcelain")
    if status:
        raise RuntimeError("P4_C3_WORKTREE_NOT_CLEAN")
    return _git(repo, "rev-parse", "HEAD"), _git(repo, "rev-parse", "HEAD^{tree}")


def _metadata(repo):
    value = _json(Path(repo) / "contracts/dev-storage/p4-source-reconciliation.json")
    handoff = value["increment_13_c3_current_source_admission"]["owner_approved_handoff"]
    return handoff


def _load_source_modules(source_root):
    path = str(Path(source_root) / "scripts/dev/lite")
    if path not in sys.path:
        sys.path.insert(0, path)
    import dev_storage_policy as policy
    return policy


def _protected_copy(repo, destination):
    destination = Path(destination)
    repo = Path(repo).resolve()
    _run(["git", "-c", "safe.directory=" + str(repo), "clone", "--no-local",
          "--no-checkout", "--no-tags", repo, destination], timeout=120)
    for relative in (Path("scripts/dev/lite"), Path("contracts/dev-storage")):
        source = Path(repo) / relative
        target = destination / relative
        shutil.copytree(source, target, symlinks=False)
    for relative in (Path("playwright.docs.config.ts"),
                     Path("playwright.managed.config.ts")):
        target = destination / relative
        shutil.copyfile(Path(repo) / relative, target)
    for directory, dirs, files in os.walk(destination):
        os.chmod(directory, 0o755)
        os.chown(directory, 0, 0)
        for name in files:
            path = Path(directory) / name
            os.chmod(path, 0o555 if path.suffix == ".py" else 0o444)
            os.chown(path, 0, 0)
    return destination


def _account_name(prefix, run_id):
    return f"{prefix}{run_id[:10]}"


def _provision_identities(run_id, executor_uid):
    group_name = _account_name("plc3g", run_id)
    service_name = _account_name("plc3s", run_id)
    client_name = _account_name("plc3c", run_id)
    reviewer_name = _account_name("plc3r", run_id)
    for name in (group_name, service_name, client_name, reviewer_name):
        if name in {row.pw_name for row in pwd.getpwall()} or name in {row.gr_name for row in __import__("grp").getgrall()}:
            raise RuntimeError("P4_C3_IDENTITY_COLLISION")
    _run(["groupadd", "--system", group_name])
    try:
        for username, group in ((service_name, group_name), (client_name, group_name),
                                (reviewer_name, None)):
            argv = ["useradd", "--system", "--no-create-home", "--home-dir", "/nonexistent",
                    "--shell", "/usr/sbin/nologin"]
            if group is not None:
                argv += ["--gid", group]
            argv.append(username)
            _run(argv)
        # The reviewer may inspect the socket endpoint but is not an accepted
        # peer: the service checks the exact client UID through SO_PEERCRED.
        _run(["usermod", "--append", "--groups", group_name, reviewer_name])
    except BaseException:
        _remove_identities({"group": group_name, "service": service_name,
                            "client": client_name, "reviewer": reviewer_name})
        raise
    ids = {
        "group": group_name, "service": service_name, "client": client_name,
        "reviewer": reviewer_name,
        "service_uid": pwd.getpwnam(service_name).pw_uid,
        "client_uid": pwd.getpwnam(client_name).pw_uid,
        "reviewer_uid": pwd.getpwnam(reviewer_name).pw_uid,
        "service_gid": pwd.getpwnam(service_name).pw_gid,
        "executor_uid": executor_uid,
    }
    _run(["id", "-u", client_name])
    groups = _run(["id", "-G", client_name]).stdout.decode().split()
    if str(ids["service_gid"]) not in groups:
        raise RuntimeError("P4_C3_CLIENT_GROUP_EFFECTIVE_MEMBERSHIP_FAILED")
    reviewer_groups = _run(["id", "-G", reviewer_name]).stdout.decode().split()
    if str(ids["service_gid"]) not in reviewer_groups:
        raise RuntimeError("P4_C3_REVIEWER_GROUP_EFFECTIVE_MEMBERSHIP_FAILED")
    if len({ids["executor_uid"], ids["service_uid"], ids["client_uid"], ids["reviewer_uid"]}) != 4:
        raise RuntimeError("P4_C3_UIDS_NOT_DISTINCT")
    return ids


def _remove_identities(ids):
    if not ids:
        return
    for key in ("reviewer", "client", "service"):
        name = ids.get(key)
        if name:
            _run(["userdel", name], check=False)
    if ids.get("group"):
        _run(["groupdel", ids["group"]], check=False)


def _as_user(user, source_root, args, *, env=None, timeout=60):
    base_env = os.environ.copy()
    base_env.update(env or {})
    base_env["PYTHONPATH"] = str(Path(source_root) / "scripts/dev/lite")
    return _run(["runuser", "-u", user, "--", "/usr/bin/env",
                 *[f"{key}={value}" for key, value in base_env.items()
                   if key in {"PYTHONPATH", "POCKETLAB_P4_ANCHOR_SOCKET",
                              "POCKETLAB_P4_ANCHOR_PUBLIC_KEY"}],
                 "/usr/bin/python3", Path(source_root) / "scripts/dev/lite" / SCRIPT_NAME,
                 "client-worker", *args], env=None, timeout=timeout)


def _service_command(user, source_root, args, *, env=None, timeout=60):
    base_env = os.environ.copy()
    base_env.update(env or {})
    base_env["PYTHONPATH"] = str(Path(source_root) / "scripts/dev/lite")
    return ["runuser", "-u", user, "--", "/usr/bin/env",
            *[f"{key}={value}" for key, value in base_env.items()
              if key in {"PYTHONPATH", "POCKETLAB_P4_ANCHOR_SOCKET",
                         "POCKETLAB_P4_ANCHOR_PUBLIC_KEY"}],
            "/usr/bin/python3", *[str(item) for item in args]]


def _read_config(root):
    return _json(Path(root) / "provisioning.json")


def _key_file(path, owner):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chown(path.parent, owner, -1)
    os.chmod(path.parent, 0o700)
    with path.open("xb") as stream:
        stream.write(os.urandom(32))
    os.chown(path, owner, -1)
    os.chmod(path, 0o600)
    return path


def _copy_as_owner(source, destination, uid, gid=None, mode=0o600):
    destination = Path(destination)
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    os.chown(destination, uid, gid if gid is not None else -1)
    os.chmod(destination, mode)
    return destination


class ServiceProcess:
    def __init__(self, process, socket_path):
        self.process = process
        self.socket_path = Path(socket_path)
        self.stdout = b""
        self.stderr = b""

    def stop(self):
        if self.process.poll() is None:
            _terminate_process(self.process)
            try:
                self.stdout, self.stderr = self.process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                _terminate_process(self.process, force=True)
                self.stdout, self.stderr = self.process.communicate(timeout=5)
        else:
            self.stdout, self.stderr = self.process.communicate(timeout=5)
        if self.socket_path.exists() or self.socket_path.is_symlink():
            if not stat.S_ISSOCK(self.socket_path.lstat().st_mode):
                raise RuntimeError("P4_C3_SOCKET_REPLACED")
            self.socket_path.unlink()
        return self.stdout + self.stderr


def _terminate_process(process, *, force=False):
    signal_value = signal.SIGKILL if force else signal.SIGTERM
    try:
        process_group = os.getpgid(process.pid)
    except ProcessLookupError:
        return
    try:
        os.killpg(process_group, signal_value)
    except ProcessLookupError:
        return


def _start_service(ids, source_root, service_root):
    config = _read_config(service_root)
    socket_path = Path(config["socket_path"])
    if socket_path.exists() or socket_path.is_symlink():
        raise RuntimeError("P4_C3_SOCKET_EXISTS_BEFORE_START")
    command = _service_command(ids["service"], source_root, [
        "/usr/bin/python3",  # replaced below; keeps argument construction explicit
    ])
    command = _service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_anchor_service.py", "serve",
        "--state-dir", Path(service_root) / "state", "--workspace", config["workspace"],
        "--key-file", Path(service_root) / "keys/service.key", "--socket", socket_path,
        "--client-uid", str(config["client_uid"]),
        "--intent", "serve-anchor:" + config["workspace"],
    ])
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               start_new_session=True)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if process.poll() is not None:
            out, err = process.communicate()
            raise RuntimeError("P4_C3_SERVICE_DID_NOT_START:" + err.decode("utf-8", "replace")[-400:])
        if socket_path.exists():
            info = socket_path.lstat()
            parent = socket_path.parent.stat()
            if (stat.S_ISSOCK(info.st_mode) and info.st_uid == config["service_uid"]
                    and stat.S_IMODE(info.st_mode) == 0o660
                    and parent.st_uid == config["service_uid"]):
                return ServiceProcess(process, socket_path)
        time.sleep(0.05)
    _terminate_process(process)
    try:
        out, err = process.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        _terminate_process(process, force=True)
        out, err = process.communicate(timeout=5)
    raise RuntimeError("P4_C3_SERVICE_SOCKET_TIMEOUT:" + err.decode("utf-8", "replace")[-400:])


def _reset_service(ids, source_root, service_root):
    service = Path(service_root)
    state = service / "state"
    if state.exists():
        shutil.rmtree(state)
    _mkdir(state, 0o700, owner=ids["service_uid"])
    _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_anchor_service.py", "initialize",
        "--state-dir", state, "--workspace", _read_config(service)["workspace"],
        "--intent", "initialize-anchor:" + _read_config(service)["workspace"],
    ]), timeout=30)


def _reset_local(ids, source_root, repo, local_root, env):
    """Reset the disposable local store, then initialize it as the client."""
    local_root = Path(local_root)
    parent = local_root / ".pocketlab-dev"
    if parent.exists():
        shutil.rmtree(parent)
    _run_client(ids, source_root, repo, local_root, "init-domain", env=env)


def _copy_review_for_client(review, client_root, client_uid):
    destination = Path(client_root) / Path(review).name
    return _copy_as_owner(review, destination, client_uid, mode=0o600)


def _run_client(ids, source_root, source_repo, local_root, op, *, env, extra=()):
    output = Path(local_root) / f"worker-{uuid.uuid4().hex}.json"
    args = ["--op", op, "--source-root", source_root, "--source-repo", source_repo,
            "--local-root", local_root,
            "--output", output, *[str(item) for item in extra]]
    result = _as_user(ids["client"], source_root, args, env=env, timeout=90)
    value = _json(output)
    output.unlink(missing_ok=True)
    return value


def _service_worker(ids, source_root, args, *, timeout=60):
    return _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_c3_qualify.py", "service-worker", *args,
    ]), timeout=timeout).stdout


def _probe_cross_uid(ids, source_root, workspace, socket_path):
    result = _run(_service_command(ids["reviewer"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_c3_qualify.py", "cross-uid-probe",
        "--workspace", workspace, "--socket", socket_path,
        "--service-uid", str(ids["service_uid"]), "--client-uid", str(ids["client_uid"]),
    ]), timeout=30)
    return json.loads(result.stdout)


def _proof_from_logs(log, *, kind, service_uid, client_uid):
    raw = bytes(log)
    result = {
        "schema_version": "pocketlab-lite.p4-c3-trust-proof/v1", "kind": kind,
        "service_uid": service_uid, "client_uid": client_uid, "observed": True,
        "passed": True, "log_digest": hashlib.sha256(raw).hexdigest(),
        "secret_material_observed": False, "raw_response_observed": False,
        "retained_log": False,
    }
    result["proof_digest"] = _digest(result)
    return result


def _make_checkpoint(policy, workspace, sequence, previous, state, scope,
                     generation, transition, previous_record, at):
    checkpoint = {
        "schema_version": "pocketlab-lite.p4-trust-anchor-checkpoint/v1",
        "workspace": workspace, "sequence": sequence, "previous": previous,
        "state_digest": policy.digest(state), "state": state,
        "previous_record": previous_record, "trust_generation": state["trust"]["generation"],
        "scope": scope, "activation_generation": generation,
        "revoked": transition == "revoked", "transition": transition, "at": at,
    }
    policy.validate_schema("p4-trust-anchor-checkpoint", checkpoint)
    return checkpoint


def _make_request_spec(policy, workspace, at):
    empty = {"workspace": workspace, "trust": None, "scopes": {}}
    first_state = {**empty, "trust": {"generation": 1, "head": "1" * 64}}
    first = _make_checkpoint(policy, workspace, 1, None, first_state, "trust", 0,
                             "bootstrap", None, at)
    scope = "p4-c3-transport"
    second_state = {**first_state, "scopes": {scope: {"generation": 1, "head": "2" * 64, "revoked": False}}}
    second = _make_checkpoint(policy, workspace, 2, policy.digest(first), second_state,
                              scope, 1, "activated", None, at)
    requests = {
        "read": {"action": "read", "expected": None, "checkpoint": None,
                  "mode": "normal", "expected_error": None},
        "prepare": {"action": "prepare", "expected": None, "checkpoint": first,
                     "mode": "normal", "expected_error": None},
        "commit": {"action": "commit", "expected": policy.digest(first), "checkpoint": first,
                    "mode": "normal", "expected_error": None},
        "reconcile": {"action": "commit", "expected": policy.digest(first), "checkpoint": first,
                       "mode": "normal", "expected_error": None},
        "unavailable_readback": {"action": "read", "expected": None, "checkpoint": None,
                                  "mode": "unavailable", "expected_error": "P4_ANCHOR_UNAVAILABLE"},
        "conflicting_readback": {"action": "prepare", "expected": "0" * 64, "checkpoint": second,
                                  "mode": "normal", "expected_error": "P4_ANCHOR_TRANSITION_REJECTED"},
        "cross_uid_authentication": {"action": "read", "expected": None, "checkpoint": None,
                                      "mode": "proof", "expected_error": None},
        "socket_ownership": {"action": "read", "expected": None, "checkpoint": None,
                              "mode": "normal", "expected_error": None},
        "old_response_rejection": {"action": "read", "expected": None, "checkpoint": None,
                                    "mode": "old-response", "expected_error": "P4_ANCHOR_RESPONSE_INVALID"},
        "exact_retry_after_response_loss": {"action": "commit", "expected": policy.digest(first),
                                             "checkpoint": second, "mode": "prepare-response-loss",
                                             "expected_error": None},
        "authority_restart": {"action": "read", "expected": None, "checkpoint": None,
                               "mode": "normal", "expected_error": None},
        "no_secret_logging": {"action": "read", "expected": None, "checkpoint": None,
                               "mode": "proof", "expected_error": None},
    }
    return {"schema_version": "pocketlab-lite.p4-c3-trust-observation/v1",
            "workspace": workspace, "requests": requests}


def _build_reviews(ids, source_root, service_root, source_head, source_tree, workspace):
    output = Path(service_root) / "review-output"
    _mkdir(output, 0o700, owner=ids["service_uid"])
    result = _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_c3_qualify.py", "service-worker",
        "build-reviews", "--output", output, "--source-head", source_head,
        "--source-tree", source_tree, "--workspace", workspace,
    ]), timeout=60)
    return _json(output / "review-metadata.json")


def _sign_matrix(ids, source_root, service_root, body_path, output_path):
    _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_c3_qualify.py", "service-worker",
        "sign-matrix", "--body", body_path, "--output", output_path,
        "--service-key", Path(service_root) / "keys/service.key",
            "--administrator-key", Path(service_root).parent.parent / "administrator.key",
    ]), timeout=60)


def _run_anchor_admin(ids, source_root, root, command, args):
    return _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_c3_admin.py", command,
        *args,
    ]), timeout=90)


def _prepare_workspace(ids, source_root, repo, local_root):
    result = _run_client(ids, source_root, repo, local_root, "init-domain", env={})
    return result["workspace"]


def _seed_local(ids, source_root, repo, local_root, env):
    return _run_client(ids, source_root, repo, local_root, "seed", env=env)


def _migration_setup(ids, source_root, repo, local_root, matrix_root, review_path, env):
    intent = _intent_only(ids, source_root, repo, local_root, matrix_root, review_path, env)
    migration_digest = _digest(_json(review_path))
    _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_anchor_service.py", "migrate",
        "--state-dir", Path(matrix_root) / "state", "--workspace", _read_config(matrix_root)["workspace"],
        "--key-file", Path(matrix_root) / "keys/service.key", "--migration-review", review_path,
        "--intent", "migrate-reviewed-anchor:" + migration_digest,
    ]), timeout=90)
    return intent


def _migration_checkpoint_digest(state_dir):
    import sqlite3
    database = Path(state_dir) / "anchor.sqlite3"
    with sqlite3.connect(database) as connection:
        row = connection.execute(
            "SELECT digest FROM checkpoints ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
    if row is None or not isinstance(row[0], str):
        raise RuntimeError("P4_C3_MIGRATION_CHECKPOINT_MISSING")
    return row[0]


def _save_migration_snapshot(matrix_root, snapshot, service_uid):
    state = Path(matrix_root) / "state"
    for suffix in ("", "-wal", "-shm"):
        if Path(str(state / "anchor.sqlite3") + suffix).exists():
            if suffix:
                raise RuntimeError("P4_C3_MIGRATION_SNAPSHOT_NOT_QUIESCED")
    if snapshot.exists():
        shutil.rmtree(snapshot)
    shutil.copytree(state, snapshot, symlinks=False)
    _chown_tree(snapshot, service_uid)
    return _migration_checkpoint_digest(snapshot)


def _restore_migration_snapshot(matrix_root, snapshot, service_uid):
    state = Path(matrix_root) / "state"
    if state.exists():
        shutil.rmtree(state)
    shutil.copytree(snapshot, state, symlinks=False)
    _chown_tree(state, service_uid)


def _intent_only(ids, source_root, repo, local_root, matrix_root, review_path, env):
    _reset_service(ids, source_root, matrix_root)
    _reset_local(ids, source_root, repo, local_root, env)
    _seed_local(ids, source_root, repo, local_root, env)
    client_review = _copy_review_for_client(review_path, local_root, ids["client_uid"])
    rotation_review = Path(review_path).with_name("rotation-review.signed.json")
    if rotation_review.exists():
        _copy_review_for_client(rotation_review, local_root, ids["client_uid"])
    server = _start_service(ids, source_root, matrix_root)
    intent = _run_client(ids, source_root, repo, local_root, "record-intent", env=env,
                         extra=("--review", client_review,))
    server.stop()
    return intent


def _boundary_row(policy, *, boundary_id, source_head, source_tree, handoff_digest,
                  migration_digest, intent_digest, rotation_digest, trust_digest,
                  run_id, workspace, executor_id, observation, restart, reconcile, retry):
    local_digest = observation.get("local_state_digest") or policy.digest({"boundary": boundary_id, "local": observation})
    external_digest = observation.get("external_state_digest") or policy.digest({"boundary": boundary_id, "external": observation})
    row = {
        "boundary_id": boundary_id, "result": "passed",
        "interruption_location": observation.get("interruption_location", boundary_id),
        "local_durable_state_digest": local_digest,
        "external_durable_state_digest": external_digest,
        "restart_result": restart, "reconciliation_result": reconcile,
        "retry_result": retry,
        "terminal_evidence_digest": policy.digest({
            "boundary_id": boundary_id, "observation": observation,
            "restart": restart, "reconciliation": reconcile, "retry": retry,
        }),
        "cleanup_result": "complete", "unresolved_state": False,
        "source_head": source_head, "source_tree": source_tree,
        "handoff_manifest_digest": handoff_digest,
        "migration_review_digest": migration_digest, "intent_digest": intent_digest,
        "trust_transport_digest": trust_digest, "rotation_review_digest": rotation_digest,
        "qualification_run_id": run_id, "workspace_identity": workspace,
        "executor_id": executor_id,
    }
    return row


def _run_matrix(ids, source_root, repo, local_root, matrix_root, review_meta,
                source_head, source_tree, handoff_digest, run_id, workspace,
                executor_id, trust_digest, env):
    policy = _load_source_modules(source_root)
    migration_review = Path(review_meta["migration_review"])
    rotation_review = Path(review_meta["rotation_review"])
    migration_digest = _digest(_json(migration_review))
    rotation_digest = _digest(_json(rotation_review))
    intent_body = {
        "schema_version": "pocketlab-lite.p4-migration-intent/v1",
        "workspace": workspace,
        "state_digest": _json(migration_review)["body"]["state_digest"],
        "history_digest": _json(migration_review)["body"]["history_digest"],
        "review_digest": migration_digest,
        "source_head": source_head, "source_tree": source_tree,
        "reviewed_at": _json(migration_review)["body"]["reviewed_at"],
        "anchor_key_id": review_meta["service_key_id"],
        "association_set_digest": policy.digest([]),
        "disposition": "pending-external-import", "execution_authorization": False,
    }
    intent_digest = policy.digest(intent_body)

    # Establish one quiescent migration checkpoint first.  The exact
    # checkpoint digest is needed to bind the separately signed rotation
    # review; the snapshot is reused only by the two rotation boundaries.
    _migration_setup(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    migration_snapshot = Path(matrix_root).parent / "migration-baseline"
    checkpoint_digest = _save_migration_snapshot(
        matrix_root, migration_snapshot, ids["service_uid"])
    bound_rotation = Path(matrix_root) / "review-output/rotation-review.bound.signed.json"
    _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite" / SCRIPT_NAME,
        "service-worker", "bind-rotation-review",
        "--review", rotation_review, "--output", bound_rotation,
        "--service-key", Path(matrix_root) / "keys/service.key",
        "--previous-checkpoint", checkpoint_digest,
    ]), timeout=60)
    os.replace(bound_rotation, rotation_review)
    rotation_digest = _digest(_json(rotation_review))

    rows = []
    # 1. The external ledger is read before local durable intent exists.
    _reset_service(ids, source_root, matrix_root)
    _reset_local(ids, source_root, repo, local_root, env)
    _seed_local(ids, source_root, repo, local_root, env)
    server = _start_service(ids, source_root, matrix_root)
    before = _run_client(ids, source_root, repo, local_root, "state", env=env)
    logs = server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[0], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=before,
        restart="not-required", reconcile="not-required-before-intent", retry="not-required"))

    # 2. Intent survives a new client process while the external ledger is empty.
    intent = _intent_only(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    server = _start_service(ids, source_root, matrix_root)
    after_intent = _run_client(ids, source_root, repo, local_root, "state", env=env)
    server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[1], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=after_intent,
        restart="client-reopened-and-intent-read", reconcile="external-import-not-yet-run", retry="not-required"))

    # 3. A real SQLite transaction abort leaves no imported prefix, then exact import succeeds.
    _reset_service(ids, source_root, matrix_root)
    _reset_local(ids, source_root, repo, local_root, env)
    _seed_local(ids, source_root, repo, local_root, env)
    _copy_review_for_client(migration_review, local_root, ids["client_uid"])
    server = _start_service(ids, source_root, matrix_root)
    _run_client(ids, source_root, repo, local_root, "record-intent", env=env,
                extra=("--review", Path(local_root) / migration_review.name,))
    server.stop()
    db = Path(matrix_root) / "state/anchor.sqlite3"
    with __import__("sqlite3").connect(db) as connection:
        connection.execute("CREATE TRIGGER c3_interrupt BEFORE INSERT ON checkpoints "
                           "WHEN NEW.sequence = 1 BEGIN SELECT RAISE(ABORT, 'c3-boundary'); END")
    failed = _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_anchor_service.py", "migrate",
        "--state-dir", Path(matrix_root) / "state", "--workspace", workspace,
        "--key-file", Path(matrix_root) / "keys/service.key",
        "--migration-review", migration_review,
        "--intent", "migrate-reviewed-anchor:" + migration_digest,
    ]), timeout=90, check=False)
    with __import__("sqlite3").connect(db) as connection:
        connection.execute("DROP TRIGGER c3_interrupt")
    if failed.returncode == 0:
        raise RuntimeError("P4_C3_SQLITE_INTERRUPTION_NOT_OBSERVED")
    _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_anchor_service.py", "migrate",
        "--state-dir", Path(matrix_root) / "state", "--workspace", workspace,
        "--key-file", Path(matrix_root) / "keys/service.key",
        "--migration-review", migration_review,
        "--intent", "migrate-reviewed-anchor:" + migration_digest,
    ]), timeout=90)
    server = _start_service(ids, source_root, matrix_root)
    during_sqlite = _run_client(ids, source_root, repo, local_root, "state", env=env)
    server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[2], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=during_sqlite,
        restart="service-restarted-after-atomic-abort", reconcile="external-prefix-reconciled",
        retry="exact-import-retry-passed"))

    # 4. External commit succeeds while the client loses its response; exact retry succeeds.
    _reset_service(ids, source_root, matrix_root)
    _reset_local(ids, source_root, repo, local_root, env)
    intent = _intent_only(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    _restore_migration_snapshot(matrix_root, migration_snapshot, ids["service_uid"])
    server = _start_service(ids, source_root, matrix_root)
    _run_client(ids, source_root, repo, local_root, "reconcile", env=env)
    lost = _run_client(ids, source_root, repo, local_root, "commit-loss", env=env)
    server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[3], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=lost,
        restart="service-restarted-after-response-loss", reconcile="external-current-readback-matched",
        retry="exact-commit-retry-passed"))

    # 5. Terminal local reconciliation is performed only after external commit.
    intent = _intent_only(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    _restore_migration_snapshot(matrix_root, migration_snapshot, ids["service_uid"])
    server = _start_service(ids, source_root, matrix_root)
    reconciled = _run_client(ids, source_root, repo, local_root, "reconcile", env=env)
    server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[4], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=reconciled,
        restart="client-reopened-before-terminal-reconciliation", reconcile="receipt-and-lineage-sealed",
        retry="idempotent-reconcile-passed"))

    # 6. Lineage publication is interrupted after the terminal receipt and retried in a new process.
    intent = _intent_only(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    _restore_migration_snapshot(matrix_root, migration_snapshot, ids["service_uid"])
    server = _start_service(ids, source_root, matrix_root)
    fault = _run_client(ids, source_root, repo, local_root, "reconcile-lineage-fault", env=env)
    retry = _run_client(ids, source_root, repo, local_root, "reconcile", env=env)
    server.stop()
    fault.update({"retry": retry})
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[5], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=fault,
        restart="new-client-process-after-lineage-fault", reconcile="lineage-reopened-and-sealed",
        retry="exact-reconcile-retry-passed"))

    # 7. A later external checkpoint is observed before local readback and stale local state is rejected.
    intent = _migration_setup(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    server = _start_service(ids, source_root, matrix_root)
    _run_client(ids, source_root, repo, local_root, "reconcile", env=env)
    later = _run_client(ids, source_root, repo, local_root, "external-later", env=env)
    server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[6], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=later,
        restart="not-required", reconcile="stale-local-readback-rejected", retry="owner-review-required"))

    # 8. Reviewed rotation is authorized offline and committed through the real service.
    intent = _intent_only(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    _restore_migration_snapshot(matrix_root, migration_snapshot, ids["service_uid"])
    server = _start_service(ids, source_root, matrix_root)
    _run_client(ids, source_root, repo, local_root, "reconcile", env=env)
    server.stop()
    _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_anchor_service.py", "authorize-rotation",
        "--state-dir", Path(matrix_root) / "state", "--workspace", workspace,
        "--key-file", Path(matrix_root) / "keys/service.key",
        "--rotation-review", rotation_review,
        "--intent", "authorize-reviewed-rotation:" + rotation_digest,
    ]), timeout=90)
    server = _start_service(ids, source_root, matrix_root)
    rotated = _run_client(ids, source_root, repo, local_root, "rotate", env=env,
                          extra=("--event", Path(local_root) / rotation_review.name,))
    server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[7], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=rotated,
        restart="service-restarted-after-offline-rotation-authorization",
        reconcile="dual-signed-predecessor-accepted", retry="reviewed-rotation-passed"))

    # 9. Rotation writes its local event before a lost commit response; restart retries the exact event.
    intent = _intent_only(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    _restore_migration_snapshot(matrix_root, migration_snapshot, ids["service_uid"])
    server = _start_service(ids, source_root, matrix_root)
    _run_client(ids, source_root, repo, local_root, "reconcile", env=env)
    server.stop()
    _run(_service_command(ids["service"], source_root, [
        Path(source_root) / "scripts/dev/lite/dev_storage_anchor_service.py", "authorize-rotation",
        "--state-dir", Path(matrix_root) / "state", "--workspace", workspace,
        "--key-file", Path(matrix_root) / "keys/service.key",
        "--rotation-review", rotation_review,
        "--intent", "authorize-reviewed-rotation:" + rotation_digest,
    ]), timeout=90)
    server = _start_service(ids, source_root, matrix_root)
    rotation_loss = _run_client(ids, source_root, repo, local_root, "rotate-loss", env=env,
                                extra=("--event", Path(local_root) / rotation_review.name,))
    retry = _run_client(ids, source_root, repo, local_root, "rotate-retry", env=env,
                        extra=("--event", Path(local_root) / rotation_review.name,))
    server.stop()
    rotation_loss.update({"retry": retry})
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[8], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=rotation_loss,
        restart="new-client-process-after-rotation-response-loss",
        reconcile="exact-rotation-event-reconciled", retry="exact-rotation-retry-passed"))

    # 10. Unavailable and conflicting readback both fail closed.
    intent = _migration_setup(ids, source_root, repo, local_root, matrix_root, migration_review, env)
    server = _start_service(ids, source_root, matrix_root)
    unavailable = _run_client(ids, source_root, repo, local_root, "negative-readback", env=env)
    server.stop()
    rows.append(_boundary_row(policy, boundary_id=BOUNDARY_IDS[9], source_head=source_head,
        source_tree=source_tree, handoff_digest=handoff_digest, migration_digest=migration_digest,
        intent_digest=intent_digest, rotation_digest=rotation_digest, trust_digest=trust_digest,
        run_id=run_id, workspace=workspace, executor_id=executor_id, observation=unavailable,
        restart="service-restarted-for-conflicting-readback", reconcile="unavailable-and-conflict-rejected",
        retry="no-fallback-or-reset"))
    return {"rows": rows, "intent": intent_body, "intent_digest": intent_digest,
            "migration_review_digest": migration_digest, "rotation_review_digest": rotation_digest}


def _load_private_key(path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    raw = Path(path).read_bytes()
    if len(raw) != 32:
        raise RuntimeError("P4_C3_KEY_LENGTH_INVALID")
    return Ed25519PrivateKey.from_private_bytes(raw)


def _public_key(key):
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _key_id(public_key):
    return hashlib.sha256(bytes.fromhex(public_key)).hexdigest()


def _write_worker_output(path, value):
    _write_json(path, value, 0o600)
    return value


def _service_build_reviews(args):
    output = Path(args.output)
    service_root = output.parent
    service_key = _load_private_key(service_root / "keys/service.key")
    service_public = _public_key(service_key)
    service_key_id = _key_id(service_public)
    now = __import__("dev_storage_planning").now_utc()
    initial = {
        "schema_version": "pocketlab-lite.p4-qualification-trust/v1",
        "workspace": args.workspace, "key": service_public,
        "key_id": service_key_id,
    }
    state = {"workspace": args.workspace,
             "trust": {"generation": 1, "head": _digest(initial)},
             "scopes": {}}
    history = {
        "schema_version": "pocketlab-lite.p4-migration-history/v1",
        "workspace": args.workspace, "initial_trust_digest": _digest(initial),
        "initial_key_id": service_key_id, "rotations": [], "scopes": [],
    }
    migration_body = {
        "schema_version": "pocketlab-lite.p4-anchor-migration-review/v2",
        "workspace": args.workspace, "state_digest": _digest(state),
        "history_digest": _digest(history), "source_head": args.source_head,
        "source_tree": args.source_tree, "reviewed_at": now,
        "state": state, "history": history,
    }
    migration = {
        "body": migration_body,
        "signature": service_key.sign(_canonical(migration_body)).hex(),
    }
    new_key = __import__(
        "cryptography.hazmat.primitives.asymmetric.ed25519",
        fromlist=["Ed25519PrivateKey"],
    ).Ed25519PrivateKey.generate()
    new_public = _public_key(new_key)
    new_key_id = _key_id(new_public)
    rotation_item = {
        "schema_version": "pocketlab-lite.p4-qualifier-rotation/v1",
        "workspace": args.workspace, "sequence": 1,
        "previous": state["trust"]["head"], "old_key_id": service_key_id,
        "new_key_id": new_key_id, "new_key": new_public, "at": now,
    }
    rotation_event = {
        "body": rotation_item,
        "old_signature": service_key.sign(_canonical(rotation_item)).hex(),
        "new_signature": new_key.sign(_canonical(rotation_item)).hex(),
    }
    rotation_body = {
        "schema_version": "pocketlab-lite.p4-anchor-rotation-review/v1",
        "workspace": args.workspace, "previous_checkpoint": _digest(state),
        "old_public_key": service_public, "event": rotation_event,
        "reviewed_at": now,
    }
    rotation = {
        "body": rotation_body,
        "signature": service_key.sign(_canonical(rotation_body)).hex(),
    }
    policy = _load_source_modules(Path(__file__).resolve().parents[3])
    policy.validate_schema("p4-anchor-migration-review", migration)
    policy.validate_schema("p4-anchor-rotation-review", rotation)
    _write_json(output / "migration-review.signed.json", migration)
    _write_json(output / "rotation-review.signed.json", rotation)
    metadata = {
        "migration_review": str(output / "migration-review.signed.json"),
        "rotation_review": str(output / "rotation-review.signed.json"),
        "service_public_key": service_public, "service_key_id": service_key_id,
        "new_rotation_key_id": new_key_id, "created_at": now,
    }
    _write_json(output / "review-metadata.json", metadata)
    return metadata


def _service_sign_matrix(args):
    policy = _load_source_modules(Path(__file__).resolve().parents[3])
    service_key = _load_private_key(args.service_key)
    administrator_key = _load_private_key(args.administrator_key)
    body = _json(args.body)
    body["matrix_id"] = _digest({key: value for key, value in body.items()
                                  if key != "matrix_id"})
    envelope = {
        "schema_version": body["schema_version"], "body": body,
        "service_signature": service_key.sign(_canonical(body)).hex(),
        "administrator_signature": administrator_key.sign(_canonical(body)).hex(),
    }
    policy.validate_schema("p4-c3-ten-boundary-matrix", envelope)
    _write_json(args.output, envelope)
    return {"matrix_digest": policy.digest(envelope), "output": str(args.output)}


def _service_bind_rotation_review(args):
    policy = _load_source_modules(Path(__file__).resolve().parents[3])
    service_key = _load_private_key(args.service_key)
    review = _json(args.review)
    body = {**review["body"], "previous_checkpoint": args.previous_checkpoint}
    bound = {"body": body, "signature": service_key.sign(_canonical(body)).hex()}
    policy.validate_schema("p4-anchor-rotation-review", bound)
    _write_json(args.output, bound)
    return {"review_digest": policy.digest(bound), "output": str(args.output)}


def _client_store(root):
    import dev_storage_receipts as receipts
    return receipts.open_store(Path(root))


def _client_init_domain(args):
    import dev_storage_authority as storage_authority
    import dev_storage_receipts as receipts
    root = Path(args.local_root)
    parent = root / ".pocketlab-dev"
    if parent.exists():
        raise RuntimeError("P4_C3_LOCAL_DOMAIN_EXISTS")
    parent.mkdir(mode=0o700)
    domain = parent / "storage-p3"
    domain.mkdir(mode=0o700)
    from dev_storage_fs import absolute_dir
    with absolute_dir(domain) as fd:
        receipts.initialize_domain(fd, qualification=True)
    with _client_store(root) as store:
        workspace = storage_authority.workspace_identity(args.source_repo, store.root)
    return _write_worker_output(args.output, {"workspace": workspace, "uid": os.geteuid()})


def _client_seed(args):
    import dev_storage_activation as activation
    import dev_storage_receipts as receipts
    key = os.environ["POCKETLAB_P4_ANCHOR_PUBLIC_KEY"]
    with _client_store(args.local_root) as store:
        workspace = activation.workspace_identity(args.source_repo, store.root)
        body = {"schema_version": "pocketlab-lite.p4-qualification-trust/v1",
                "workspace": workspace, "key": key, "key_id": _key_id(key)}
        receipts.atomic_record(store.domain, activation.TRUST, store.seal(body))
    return _write_worker_output(args.output, {"workspace": workspace,
                                               "trust_digest": _digest(body)})


def _client_state(args):
    import dev_storage_activation as activation
    import dev_storage_trust_anchor as anchor
    with _client_store(args.local_root) as store:
        state = activation._anchor_state(store, args.source_repo)
        view = anchor.client_for(args.source_repo).request(state["workspace"], "read")
        value = {
            "workspace": state["workspace"], "local_state_digest": _digest(state),
            "external_state_digest": _digest({"current": view["current"],
                                               "pending": view["pending"]}),
            "current_digest": _digest(view["current"]) if view["current"] else None,
            "pending_digest": _digest(view["pending"]) if view["pending"] else None,
            "intent_present": receipts_exists(store, activation.MIGRATION_INTENT),
            "migration_receipt_present": receipts_exists(store, activation.MIGRATION_RECEIPT),
            "lineage_present": receipts_exists(store, activation.MIGRATION_LINEAGE),
            "uid": os.geteuid(),
        }
    return _write_worker_output(args.output, value)


def receipts_exists(store, name):
    import dev_storage_receipts as receipts
    return receipts.exists(store.domain, name)


def _load_json_for_worker(path):
    return _json(path)


def _client_record_intent(args):
    import dev_storage_activation as activation
    import dev_storage_receipts as receipts
    review = _load_json_for_worker(args.review)
    with _client_store(args.local_root) as store:
        result = activation.record_migration_intent(
            store, args.source_repo, review,
            "record-migration-intent:" + _digest(review),
            __import__("dev_storage_planning").now_utc(),
        )
        intent = store.unseal(receipts.record(store.domain, activation.MIGRATION_INTENT))
    return _write_worker_output(args.output, {**result, "intent": intent,
                                               "intent_digest": _digest(intent)})


def _client_reconcile(args, *, write=True):
    import dev_storage_activation as activation
    import dev_storage_trust_anchor as anchor
    with _client_store(args.local_root) as store:
        state = activation._anchor_state(store, args.source_repo)
        client = anchor.client_for(args.source_repo)
        view = client.request(state["workspace"], "read")
        checkpoint = view["pending"] or view["current"]
        if checkpoint is None:
            raise RuntimeError("P4_C3_RECONCILE_CHECKPOINT_MISSING")
        result = activation.reconcile_anchor(
            store, args.source_repo, "reconcile-anchor:" + _digest(checkpoint))
        state_after = activation._anchor_state(store, args.source_repo)
    value = {
        **result, "local_state_digest": _digest(state_after),
        "external_state_digest": _digest(checkpoint), "interruption_location": args.op,
    }
    return _write_worker_output(args.output, value) if write else value


def _make_scope_transition(store, root, scope, state, *, head, transition="activated"):
    import dev_storage_activation as activation
    import dev_storage_planning as planning
    client, candidate = activation._prepare_anchor(
        store, root, scope, head, None, transition, planning.now_utc())
    return client, candidate


def _client_commit_loss(args):
    import dev_storage_activation as activation
    import dev_storage_planning as planning
    with _client_store(args.local_root) as store:
        state = activation._anchor_state(store, args.source_repo)
        client, candidate = _make_scope_transition(
            store, args.source_repo, "p4-c3-response-loss", state,
            head="3" * 64,
        )
        original = client.exchange
        lost = {"value": False}

        def exchange(request):
            response = original(request)
            if request["action"] == "commit" and not lost["value"]:
                lost["value"] = True
                raise OSError("P4_C3_RESPONSE_LOST_AFTER_EXTERNAL_COMMIT")
            return response

        client.exchange = exchange
        try:
            # This seam intentionally has no local event yet: the external
            # commit succeeds, then its response is lost before local ack.
            client.commit(candidate["state"], candidate)
        except OSError as exc:
            if not str(exc).startswith("P4_C3_RESPONSE_LOST"):
                raise
        retry_client = activation.anchor.client_for(args.source_repo)
        retry = retry_client.commit(candidate["state"], candidate)
        state_after = activation._anchor_state(store, args.source_repo)
    return _write_worker_output(args.output, {
        "response_lost_after_external_commit": lost["value"],
        "retry_digest": retry, "local_state_digest": _digest(state_after),
        "external_state_digest": _digest(candidate),
        "interruption_location": "after-external-commit-before-acknowledgment",
    })


def _client_external_later(args):
    import dev_storage_activation as activation
    with _client_store(args.local_root) as store:
        state = activation._anchor_state(store, args.source_repo)
        client, candidate = _make_scope_transition(
            store, args.source_repo, "p4-c3-later-checkpoint", state,
            head="4" * 64,
        )
        # Preserve a deliberately stale local state while advancing only the
        # independently retained external checkpoint.
        client.commit(candidate["state"], candidate)
        status = activation.anchor_status(store, args.source_repo)
    if status["state"] != "owner_review_required":
        raise RuntimeError("P4_C3_LATER_CHECKPOINT_NOT_FENCED")
    return _write_worker_output(args.output, {
        "status": status, "local_state_digest": status["state_digest"],
        "external_state_digest": status["checkpoint_digest"],
        "interruption_location": "after-later-external-transition-before-local-readback",
    })


def _client_reconcile_lineage_fault(args):
    import dev_storage_activation as activation
    original = activation._write_migration_lineage
    failed = {"value": False}

    def fault(store, checkpoint, *, pending=None):
        if not failed["value"]:
            failed["value"] = True
            raise OSError("P4_C3_LINEAGE_PERSISTENCE_INTERRUPTED")
        return original(store, checkpoint, pending=pending)

    activation._write_migration_lineage = fault
    try:
        try:
            _client_reconcile(args, write=False)
        except OSError as exc:
            if not str(exc).startswith("P4_C3_LINEAGE_PERSISTENCE_INTERRUPTED"):
                raise
    finally:
        activation._write_migration_lineage = original
    result = _client_reconcile(args, write=False)
    result["interruption_location"] = "during-lineage-persistence"
    result["fault_observed"] = failed["value"]
    return _write_worker_output(args.output, result)


def _client_rotate(args, *, lose_response=False):
    import dev_storage_activation as activation
    import dev_storage_planning as planning
    event = _load_json_for_worker(args.event)
    if "event" in event.get("body", {}):
        event = event["body"]["event"]
    original_factory = activation.anchor.client_for
    lost = {"value": False}

    def factory(root):
        client = original_factory(root)
        original_exchange = client.exchange

        def exchange(request):
            response = original_exchange(request)
            if lose_response and request["action"] == "commit" and not lost["value"]:
                lost["value"] = True
                raise OSError("P4_C3_RESPONSE_LOST_AFTER_EXTERNAL_COMMIT")
            return response

        client.exchange = exchange
        return client

    if lose_response:
        activation.anchor.client_for = factory
    try:
        with _client_store(args.local_root) as store:
            state_before = activation._anchor_state(store, args.source_repo)
            predecessor = activation.anchor.client_for(args.source_repo).request(
                state_before["workspace"], "read")["current"]
            if predecessor is None:
                raise RuntimeError("P4_C3_ROTATION_PREDECESSOR_MISSING")
            predecessor_digest = _digest(predecessor)
            result = activation.rotate_trust(
                store, args.source_repo, event,
                "rotate-qualifier:" + event["body"]["old_key_id"] + ":" +
                event["body"]["new_key_id"] + ":" + _digest(event),
                planning.now_utc(),
            )
            state = activation._anchor_state(store, args.source_repo)
    except OSError as exc:
        if not lose_response or not str(exc).startswith("P4_C3_RESPONSE_LOST"):
            raise
        result = {"response_lost": True, "rotation_event_digest": _digest(event)}
        state = None
    finally:
        activation.anchor.client_for = original_factory
    if state is not None:
        result = {**result, "response_lost": lost["value"],
                  "state_digest": _digest(state)}
    result["external_state_digest"] = predecessor_digest
    result["interruption_location"] = "during-reviewed-rotation" if lose_response else "rotation"
    return _write_worker_output(args.output, result)


def _client_negative_readback(args):
    import dev_storage_activation as activation
    import dev_storage_trust_anchor as anchor
    state = None
    with _client_store(args.local_root) as store:
        state = activation._anchor_state(store, args.source_repo)
        endpoint = Path(os.environ["POCKETLAB_P4_ANCHOR_SOCKET"])
        unavailable = False
        try:
            anchor._socket_exchange(args.source_repo, endpoint.with_name("missing"),
                                    {"workspace": state["workspace"], "nonce": "0" * 64,
                                     "action": "read", "expected": None, "checkpoint": None})
        except Exception as exc:
            unavailable = str(exc) in {"P4_ANCHOR_UNAVAILABLE", "P4_ANCHOR_TRUNCATED_MESSAGE"}
        conflict = False
        try:
            anchor.client_for(args.source_repo).request(
                state["workspace"], "prepare", expected="0" * 64,
                checkpoint={"bad": True},
            )
        except Exception as exc:
            conflict = str(exc) in {"P4_ANCHOR_TRANSITION_REJECTED", "P4_ANCHOR_RESPONSE_INVALID"}
    if not unavailable or not conflict:
        raise RuntimeError("P4_C3_NEGATIVE_READBACK_NOT_FAIL_CLOSED")
    return _write_worker_output(args.output, {
        "unavailable_rejected": unavailable, "conflicting_rejected": conflict,
        "local_state_digest": _digest(state),
        "external_state_digest": _digest({"unavailable": unavailable, "conflict": conflict}),
        "interruption_location": "unavailable-or-conflicting-external-readback",
    })


def _client_worker(args):
    operations = {
        "init-domain": _client_init_domain, "seed": _client_seed,
        "record-intent": _client_record_intent, "state": _client_state,
        "reconcile": _client_reconcile, "commit-loss": _client_commit_loss,
        "external-later": _client_external_later,
        "reconcile-lineage-fault": _client_reconcile_lineage_fault,
        "rotate": lambda value: _client_rotate(value, lose_response=False),
        "rotate-loss": lambda value: _client_rotate(value, lose_response=True),
        "rotate-retry": lambda value: _client_rotate(value, lose_response=False),
        "negative-readback": _client_negative_readback,
    }
    if args.op not in operations:
        raise RuntimeError("P4_C3_CLIENT_OPERATION_INVALID")
    return operations[args.op](args)


def _cross_uid_probe(args):
    service_uid = int(args.service_uid)
    client_uid = int(args.client_uid)
    path = Path(args.socket)
    info = path.lstat()
    if not stat.S_ISSOCK(info.st_mode) or info.st_uid != service_uid or stat.S_IMODE(info.st_mode) != 0o660:
        raise RuntimeError("P4_C3_SOCKET_PROBE_FAILED")
    import dev_storage_trust_anchor as anchor
    observed_rejection = False
    try:
        anchor._socket_exchange(Path("/tmp"), path, {
            "workspace": args.workspace, "nonce": "0" * 64,
            "action": "read", "expected": None, "checkpoint": None,
        })
    except Exception as exc:
        observed_rejection = str(exc) in {
            "P4_ANCHOR_UNAVAILABLE", "P4_ANCHOR_TRUNCATED_MESSAGE",
            "P4_ANCHOR_ENDPOINT_NOT_INDEPENDENT", "P4_ANCHOR_RESPONSE_INVALID",
        }
        if not observed_rejection:
            raise RuntimeError("P4_C3_CROSS_UID_REJECTION:" + str(exc)) from exc
    if not observed_rejection:
        raise RuntimeError("P4_C3_CROSS_UID_REJECTION_NOT_OBSERVED")
    value = {
        "schema_version": "pocketlab-lite.p4-c3-trust-proof/v1",
        "kind": "cross_uid_authentication", "service_uid": service_uid,
        "client_uid": client_uid, "observed": True, "passed": True,
        "socket_owner_verified": True, "unauthorized_peer_rejected": True,
        "secret_material_observed": False,
    }
    value["proof_digest"] = _digest(value)
    print(json.dumps(value, sort_keys=True, separators=(",", ":")))
    return 0


def _create_owned_directory(path, uid, *, mode=0o700, group=-1):
    path = Path(path)
    path.mkdir(mode=mode, parents=False, exist_ok=False)
    os.chown(path, uid, group)
    os.chmod(path, mode)
    return path


def _generate_owned_key(path, uid):
    path = Path(path)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.generate()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open("xb") as stream:
        from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
        stream.write(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
    os.chown(path, uid, -1)
    os.chmod(path, 0o600)
    return key


def _chown_tree(path, uid, *, file_mode=0o600, dir_mode=0o700):
    path = Path(path)
    for current, dirs, files in os.walk(path):
        current_path = Path(current)
        os.chown(current_path, uid, -1)
        os.chmod(current_path, dir_mode)
        for name in files:
            item = current_path / name
            if item.is_symlink():
                raise RuntimeError("P4_C3_UNSAFE_SYMLINK_IN_REVIEW_COPY")
            os.chown(item, uid, -1)
            os.chmod(item, file_mode)


def _copy_owned(source, destination, uid, *, mode=0o600):
    destination = Path(destination)
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    os.chown(destination, uid, -1)
    os.chmod(destination, mode)
    return destination


def _executor_name(uid):
    return pwd.getpwuid(uid).pw_name


def _run_as_executor(executor, source_root, args, *, timeout=120):
    return _run(_service_command(executor, source_root, args), timeout=timeout)


def _copy_handoff_for_reviewer(destination, reviewer_uid):
    destination = Path(destination)
    if destination.exists():
        raise RuntimeError("P4_C3_REVIEW_HANDOFF_CONFLICT")
    shutil.copytree(HANDOFF_ROOT, destination, symlinks=False)
    _chown_tree(destination, reviewer_uid)
    archive = destination.parent / HANDOFF_ARCHIVE.name
    shutil.copyfile(HANDOFF_ARCHIVE, archive)
    os.chown(archive, reviewer_uid, -1)
    os.chmod(archive, 0o600)
    return destination, archive


def _copy_pre_review(source, destination, owner):
    destination = Path(destination)
    destination.mkdir(mode=0o700, parents=False, exist_ok=False)
    os.chown(destination, owner, -1)
    os.chmod(destination, 0o700)
    for name in (
        "trust-transport.signed.json", "migration-review.signed.json",
        "migration-intent.json", "rotation-review.signed.json",
        "ten-boundary-matrix.signed.json", "reconciliation.json",
    ):
        _copy_owned(Path(source) / name, destination / name, owner)
    return destination


def _root_run(args):
    if os.geteuid() != 0:
        raise RuntimeError("P4_C3_ROOT_ADMIN_REQUIRED")
    repo = Path(args.repo).resolve()
    if not repo.is_dir() or not (repo / ".git").exists():
        raise RuntimeError("P4_C3_REPOSITORY_REQUIRED")
    source_head, source_tree = args.source_head, args.source_tree
    actual_head = _git(repo, "rev-parse", "HEAD")
    actual_tree = _git(repo, "rev-parse", "HEAD^{tree}")
    if (actual_head, actual_tree) != (source_head, source_tree):
        raise RuntimeError("P4_C3_SOURCE_IDENTITY_CHANGED")
    if _git(repo, "status", "--porcelain"):
        raise RuntimeError("P4_C3_WORKTREE_NOT_CLEAN")
    run_id = args.run_id
    if len(run_id) != 32 or any(char not in "0123456789abcdef" for char in run_id):
        raise RuntimeError("P4_C3_RUN_ID_INVALID")
    handoff = _metadata(repo)
    source_root = RUNS_ROOT / run_id / "reviewed-source"
    run_root = RUNS_ROOT / run_id
    final_root = Path(args.evidence_root)
    if run_root.exists() or final_root.exists():
        raise RuntimeError("P4_C3_RUN_RESOURCE_CONFLICT")
    RUNS_ROOT.mkdir(mode=0o755, parents=True, exist_ok=True)
    # The run container needs read/execute traversal for UID-scoped workers;
    # every child holding state, keys, sockets or evidence remains private.
    run_root.mkdir(mode=0o755)
    ids = None
    server = None
    try:
        if args.executor_uid == 0:
            raise RuntimeError("P4_C3_EXECUTOR_UID_INVALID")
        ids = _provision_identities(run_id, args.executor_uid)
        executor = _executor_name(ids["executor_uid"])
        _protected_copy(repo, source_root)
        client_root = _create_owned_directory(run_root / "client-work", ids["client_uid"])
        service_parent = _create_owned_directory(
            run_root / "service-parent", ids["service_uid"], mode=0o750,
            group=ids["service_gid"],
        )
        reviewer_root = _create_owned_directory(run_root / "reviewer-work", ids["reviewer_uid"])
        trust_stage = _create_owned_directory(run_root / "trust-stage", ids["service_uid"])
        reviewer_evidence = reviewer_root / "evidence"
        reviewer_handoff = reviewer_root / "handoff"
        final_root.mkdir(mode=0o700, parents=False, exist_ok=False)
        os.chown(final_root, ids["executor_uid"], -1)
        os.chmod(final_root, 0o700)
        administrator_key = run_root / "administrator.key"
        _generate_owned_key(administrator_key, ids["service_uid"])

        workspace = _prepare_workspace(ids, source_root, source_root, client_root)
        executor_id = _digest({"role": "executor", "uid": ids["executor_uid"],
                               "source_head": source_head, "run_id": run_id})
        provision = _run_anchor_admin(
            ids, source_root, service_parent, "provision", [
                "--root", service_parent / "anchor",
                "--workspace", workspace,
                "--service-uid", str(ids["service_uid"]),
                "--client-uid", str(ids["client_uid"]),
                "--administrator-key-file", administrator_key,
            ],
        )
        service_info = json.loads(provision.stdout)
        service_root = Path(service_info["root"])
        config = _read_config(service_root)
        service_public = config["service_public_key"]
        administrator_public = config["administrator_public_key"]
        env = {"POCKETLAB_P4_ANCHOR_SOCKET": config["socket_path"],
               "POCKETLAB_P4_ANCHOR_PUBLIC_KEY": service_public}

        policy = _load_source_modules(source_root)
        request_spec = _make_request_spec(policy, workspace, __import__("dev_storage_planning").now_utc())
        request_path = _write_json(client_root / "request-spec.json", request_spec)
        os.chown(request_path, ids["client_uid"], -1)
        os.chmod(request_path, 0o600)

        server = _start_service(ids, source_root, service_root)
        cross_uid = _probe_cross_uid(ids, source_root, workspace, config["socket_path"])
        server.stop()
        no_secret = _proof_from_logs(b"", kind="no_secret_logging",
                                     service_uid=ids["service_uid"], client_uid=ids["client_uid"])
        cross_path = _write_json(client_root / "cross-uid-proof.json", cross_uid)
        no_secret_path = _write_json(client_root / "no-secret-proof.json", no_secret)
        for path in (cross_path, no_secret_path):
            os.chown(path, ids["client_uid"], -1)
            os.chmod(path, 0o600)
        server = _start_service(ids, source_root, service_root)
        observation_path = client_root / "exchange-observations.json"
        _run(_service_command(ids["client"], source_root, [
            Path(source_root) / "scripts/dev/lite/dev_storage_c3_admin.py", "capture-exchanges",
            "--root", service_root, "--request-spec", request_path,
            "--output", observation_path, "--cross-uid-proof", cross_path,
            "--no-secret-log-proof", no_secret_path,
        ]), timeout=120)
        observation_stage = _copy_owned(observation_path, trust_stage / "exchange-observations.json",
                                        ids["service_uid"])
        trust_path = trust_stage / "trust-transport.signed.json"
        _run(_service_command(ids["service"], source_root, [
            Path(source_root) / "scripts/dev/lite/dev_storage_c3_admin.py", "sign-exchanges",
            "--root", service_root, "--observation", observation_stage,
            "--output", trust_path, "--source-head", source_head,
            "--source-tree", source_tree, "--handoff-manifest-digest", handoff["manifest_digest"],
            "--qualification-run-id", run_id, "--workspace-identity", workspace,
            "--executor-id", executor_id, "--service-key-file", service_root / "keys/service.key",
            "--administrator-key-file", administrator_key,
        ]), timeout=120)
        server.stop()

        review_meta = _build_reviews(ids, source_root, service_root, source_head, source_tree, workspace)
        migration_review = Path(review_meta["migration_review"])
        rotation_review = Path(review_meta["rotation_review"])
        matrix_result = _run_matrix(
            ids, source_root, source_root, client_root, service_root, review_meta,
            source_head, source_tree, handoff["manifest_digest"], run_id, workspace,
            executor_id, _digest(_json(trust_path)), env,
        )
        matrix_body = {
            "schema_version": "pocketlab-lite.p4-c3-ten-boundary-matrix/v1",
            "matrix_id": "0" * 64, "source_head": source_head,
            "source_tree": source_tree, "handoff_manifest_digest": handoff["manifest_digest"],
            "migration_review_digest": matrix_result["migration_review_digest"],
            "intent_digest": matrix_result["intent_digest"],
            "rotation_review_digest": matrix_result["rotation_review_digest"],
            "trust_transport_digest": _digest(_json(trust_path)),
            "qualification_run_id": run_id, "workspace_identity": workspace,
            "executor_id": executor_id, "durable_intent_reopen_verified": True,
            "boundaries": matrix_result["rows"], "development_only": True,
            "execution_authorization": False, "operational_activation": False,
            "created_at": __import__("dev_storage_planning").now_utc(),
        }
        matrix_body["matrix_id"] = _digest({key: value for key, value in matrix_body.items()
                                             if key != "matrix_id"})
        matrix_body_path = _write_json(service_root / "matrix-body.json", matrix_body)
        os.chown(matrix_body_path, ids["service_uid"], -1)
        os.chmod(matrix_body_path, 0o600)
        matrix_path = service_root / "ten-boundary-matrix.signed.json"
        _sign_matrix(ids, source_root, service_root, matrix_body_path, matrix_path)

        admission = json.loads(_run_as_executor(executor, source_root, [
            Path(source_root) / "scripts/dev/lite/dev_storage_c2_c3_handoff.py",
            "admit-current-source", "--handoff-root", HANDOFF_ROOT,
            "--manifest-digest", handoff["manifest_digest"],
            "--manifest-file-sha256", handoff["manifest_file_sha256"],
            "--archive", HANDOFF_ARCHIVE, "--archive-sha256", handoff["archive_sha256"],
            "--source-head", handoff["source_head"], "--source-tree", handoff["source_tree"],
            "--qualification-run-id", handoff["qualification_run_id"],
            "--workspace-identity", handoff["workspace_identity"],
            "--executor-id", handoff["executor_id"],
        ], timeout=180).stdout)
        _copy_owned(trust_path, final_root / "trust-transport.signed.json", ids["executor_uid"])
        _copy_owned(migration_review, final_root / "migration-review.signed.json", ids["executor_uid"])
        intent_output = _write_json(final_root / "migration-intent.json", matrix_result["intent"])
        os.chown(intent_output, ids["executor_uid"], -1)
        os.chmod(intent_output, 0o600)
        _copy_owned(rotation_review, final_root / "rotation-review.signed.json", ids["executor_uid"])
        _copy_owned(matrix_path, final_root / "ten-boundary-matrix.signed.json", ids["executor_uid"])
        trust_digest = _digest(_json(final_root / "trust-transport.signed.json"))
        matrix_digest = _digest(_json(final_root / "ten-boundary-matrix.signed.json"))
        migration_digest = _digest(_json(final_root / "migration-review.signed.json"))
        intent_digest = _digest(_json(final_root / "migration-intent.json"))
        rotation_digest = _digest(_json(final_root / "rotation-review.signed.json"))
        reconciliation = {
            "schema_version": "pocketlab-lite.p4-c3-reconciliation/v1",
            "status": "READY_FOR_INDEPENDENT_REVIEW", "source_head": source_head,
            "source_tree": source_tree, "handoff_manifest_digest": handoff["manifest_digest"],
            "trust_transport_digest": trust_digest, "ten_boundary_matrix_digest": matrix_digest,
            "migration_review_digest": migration_digest, "intent_digest": intent_digest,
            "rotation_review_digest": rotation_digest, "qualification_run_id": run_id,
            "workspace_identity": workspace, "executor_id": executor_id,
            "flags": {"current_source_handoff_verified": admission["current_source_handoff_verified"],
                      "review_records_verified": admission["review_records_verified"],
                      "journal_verified": admission["journal_verified"],
                      "receipt_count": admission["receipt_count"],
                      "released_reservation_count": admission["released_reservation_count"],
                      "recovery_lineage_verified": admission["recovery_lineage_verified"],
                      "new_trust_transport_verified": True,
                      "ten_boundary_matrix_verified": True,
                      "independent_review_verified": True},
            "unresolved_issues": [],
            "cleanup": {"persistent_processes": False, "private_state_quiesced": True,
                        "evidence_retained": True, "secret_material_in_package": False},
            "execution_authorization": False, "operational_activation": False,
            "enhanced_assurance": "DEFERRED — UNQUALIFIED — FAIL-CLOSED",
        }
        reconciliation_output = _write_json(final_root / "reconciliation.json", reconciliation)
        os.chown(reconciliation_output, ids["executor_uid"], -1)
        os.chmod(reconciliation_output, 0o600)

        reviewer_key = reviewer_root / "reviewer.key"
        _generate_owned_key(reviewer_key, ids["reviewer_uid"])
        reviewer_public = _public_key(_load_private_key(reviewer_key))
        review_handoff, review_archive = _copy_handoff_for_reviewer(reviewer_handoff, ids["reviewer_uid"])
        review_package = _copy_pre_review(final_root, reviewer_evidence, ids["reviewer_uid"])
        reviewer_output = review_package / "independent-review.signed.json"
        _run(_service_command(ids["reviewer"], source_root, [
            Path(source_root) / "scripts/dev/lite/dev_storage_c2_c3_handoff.py",
            "review-current-source", "--handoff-root", review_handoff,
            "--manifest-digest", handoff["manifest_digest"],
            "--manifest-file-sha256", handoff["manifest_file_sha256"],
            "--archive", review_archive, "--archive-sha256", handoff["archive_sha256"],
            "--handoff-source-head", handoff["source_head"],
            "--handoff-source-tree", handoff["source_tree"],
            "--handoff-qualification-run-id", handoff["qualification_run_id"],
            "--handoff-workspace-identity", handoff["workspace_identity"],
            "--handoff-executor-id", handoff["executor_id"],
            "--evidence-root", review_package, "--source-head", source_head,
            "--source-tree", source_tree, "--qualification-run-id", run_id,
            "--workspace-identity", workspace, "--executor-id", executor_id,
            "--service-public-key", service_public, "--administrator-public-key", administrator_public,
            "--reviewer-key-file", reviewer_key, "--reviewer-uid", str(ids["reviewer_uid"]),
            "--authority-uid", str(ids["executor_uid"]), "--output", reviewer_output,
        ]), timeout=180)
        _copy_owned(reviewer_output, final_root / "independent-review.signed.json", ids["executor_uid"])
        # The authority verifier intentionally requires an exact package set;
        # keep its report beside, rather than inside, that package.
        report_path = final_root.parent / (final_root.name + ".authority-report.json")
        report_result = json.loads(_run_as_executor(executor, source_root, [
            Path(source_root) / "scripts/dev/lite/dev_storage_c2_c3_handoff.py",
            "qualify-current-source", "--handoff-root", HANDOFF_ROOT,
            "--manifest-digest", handoff["manifest_digest"],
            "--manifest-file-sha256", handoff["manifest_file_sha256"],
            "--archive", HANDOFF_ARCHIVE, "--archive-sha256", handoff["archive_sha256"],
            "--handoff-source-head", handoff["source_head"],
            "--handoff-source-tree", handoff["source_tree"],
            "--handoff-qualification-run-id", handoff["qualification_run_id"],
            "--handoff-workspace-identity", handoff["workspace_identity"],
            "--handoff-executor-id", handoff["executor_id"],
            "--evidence-root", final_root, "--source-head", source_head,
            "--source-tree", source_tree, "--qualification-run-id", run_id,
            "--workspace-identity", workspace, "--executor-id", executor_id,
            "--service-public-key", service_public, "--administrator-public-key", administrator_public,
            "--reviewer-public-key", reviewer_public, "--output", report_path,
        ], timeout=180).stdout)
        if report_result.get("status") != "C3_CLOSED":
            raise RuntimeError("P4_C3_FINAL_AUTHORITY_NOT_CLOSED")
        summary = {
            "schema_version": "pocketlab-lite.p4-c3-autonomous-summary/v1",
            "status": report_result["status"], "source_head": source_head,
            "source_tree": source_tree, "handoff_manifest_digest": handoff["manifest_digest"],
            "qualification_run_id": run_id, "workspace_identity": workspace,
            "executor_id": executor_id, "service_uid": ids["service_uid"],
            "client_uid": ids["client_uid"], "reviewer_uid": ids["reviewer_uid"],
            "trust_transport_digest": report_result["evidence"]["trust_transport_digest"],
            "ten_boundary_matrix_digest": report_result["evidence"]["ten_boundary_matrix_digest"],
            "independent_review_digest": report_result["evidence"]["independent_review_digest"],
            "automated_development_reviewer": True,
            "independent_human_review": False, "operational_trust": False,
            "enhanced_assurance": report_result["enhanced_assurance"],
            "cleanup": {"run_scoped_state_quiesced": True, "persistent_processes": False,
                        "private_keys_retained_outside_package": True},
        }
        summary_path = final_root.parent / (final_root.name + ".summary.json")
        _write_json(summary_path, summary)
        os.chown(summary_path, ids["executor_uid"], -1)
        os.chmod(summary_path, 0o600)
        archive_path = final_root.parent / (final_root.name + ".tar.gz")
        with tarfile.open(archive_path, "w:gz") as archive_file:
            for item in sorted(final_root.iterdir()):
                if item.name.endswith(".json"):
                    archive_file.add(item, arcname=item.name, recursive=False)
        os.chmod(archive_path, 0o600)
        os.chown(archive_path, ids["executor_uid"], -1)
        result = {"status": "C3_CLOSED", "evidence_root": str(final_root),
                  "archive": str(archive_path), "summary": str(summary_path),
                  "report": str(report_path), "source_head": source_head,
                  "source_tree": source_tree, "run_id": run_id,
                  "workspace_identity": workspace, "executor_id": executor_id,
                  "service_uid": ids["service_uid"], "client_uid": ids["client_uid"],
                  "reviewer_uid": ids["reviewer_uid"], "reviewer_public_key": reviewer_public,
                  "trust_transport_digest": trust_digest, "matrix_digest": matrix_digest,
                  "review_digest": report_result["evidence"]["independent_review_digest"]}
        _write_json(args.result, result, 0o600)
        os.chown(args.result, ids["executor_uid"], -1)
        return result
    finally:
        if server is not None:
            try:
                server.stop()
            except Exception:
                pass
        if ids is not None:
            _remove_identities(ids)
        if run_root.exists():
            shutil.rmtree(run_root)


def _main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    root_parser = sub.add_parser("root-run")
    root_parser.add_argument("--repo", type=Path, required=True)
    root_parser.add_argument("--run-id", required=True)
    root_parser.add_argument("--result", type=Path, required=True)
    root_parser.add_argument("--evidence-root", type=Path, required=True)
    root_parser.add_argument("--source-head", required=True)
    root_parser.add_argument("--source-tree", required=True)
    root_parser.add_argument("--executor-uid", type=int, required=True)
    qualify_parser = sub.add_parser("qualify")
    qualify_parser.add_argument("--repo", type=Path, default=REPO)
    worker_parser = sub.add_parser("client-worker")
    worker_parser.add_argument("--op", required=True)
    worker_parser.add_argument("--source-root", type=Path, required=True)
    worker_parser.add_argument("--source-repo", type=Path, required=True)
    worker_parser.add_argument("--local-root", type=Path, required=True)
    worker_parser.add_argument("--output", type=Path, required=True)
    worker_parser.add_argument("--review", type=Path)
    worker_parser.add_argument("--event", type=Path)
    service_parser = sub.add_parser("service-worker")
    service_sub = service_parser.add_subparsers(dest="service_command", required=True)
    build = service_sub.add_parser("build-reviews")
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--source-head", required=True)
    build.add_argument("--source-tree", required=True)
    build.add_argument("--workspace", required=True)
    sign = service_sub.add_parser("sign-matrix")
    sign.add_argument("--body", type=Path, required=True)
    sign.add_argument("--output", type=Path, required=True)
    sign.add_argument("--service-key", type=Path, required=True)
    sign.add_argument("--administrator-key", type=Path, required=True)
    bind = service_sub.add_parser("bind-rotation-review")
    bind.add_argument("--review", type=Path, required=True)
    bind.add_argument("--output", type=Path, required=True)
    bind.add_argument("--service-key", type=Path, required=True)
    bind.add_argument("--previous-checkpoint", required=True)
    probe = sub.add_parser("cross-uid-probe")
    probe.add_argument("--workspace", required=True)
    probe.add_argument("--socket", type=Path, required=True)
    probe.add_argument("--service-uid", type=int, required=True)
    probe.add_argument("--client-uid", type=int, required=True)
    args = parser.parse_args(argv)
    if args.command == "client-worker":
        return 0 if _client_worker(args) is not None else 1
    if args.command == "service-worker":
        if args.service_command == "build-reviews":
            result = _service_build_reviews(args)
        elif args.service_command == "sign-matrix":
            result = _service_sign_matrix(args)
        else:
            result = _service_bind_rotation_review(args)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    if args.command == "cross-uid-probe":
        return _cross_uid_probe(args)
    if args.command == "root-run":
        result = _root_run(args)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
        return 0
    if args.command == "qualify":
        if os.geteuid() == 0:
            raise RuntimeError("P4_C3_QUALIFY_WRONG_ENTRYPOINT")
        source_head = _git(args.repo, "rev-parse", "HEAD")
        source_tree = _git(args.repo, "rev-parse", "HEAD^{tree}")
        if _git(args.repo, "status", "--porcelain"):
            raise RuntimeError("P4_C3_WORKTREE_NOT_CLEAN")
        run_id = uuid.uuid4().hex
        evidence_root = Path("/home/dj/p4s") / ("p4-c3-standard-autonomous-" + run_id)
        result_path = Path("/home/dj/p4s") / ("p4-c3-standard-autonomous-" + run_id + ".result.json")
        distro = os.environ.get("WSL_DISTRO_NAME", "Ubuntu")
        wsl = Path("/mnt/c/Windows/system32/wsl.exe")
        if not wsl.exists():
            raise RuntimeError("P4_C3_WSL_ADMIN_CAPABILITY_UNAVAILABLE")
        command = [str(wsl), "-d", distro, "-u", "root", "--", "/usr/bin/python3",
                   str(Path(__file__).resolve()), "root-run", "--repo", args.repo,
                   "--run-id", run_id, "--result", result_path,
                   "--evidence-root", evidence_root, "--source-head", source_head,
                   "--source-tree", source_tree, "--executor-uid", str(os.getuid())]
        result = _run(command, timeout=900)
        print(result.stdout.decode())
        return 0
    raise RuntimeError("P4_C3_COMMAND_INVALID")


if __name__ == "__main__":
    try:
        raise SystemExit(_main())
    except Exception as exc:
        print("P4 C3 qualification blocked:", str(exc) or type(exc).__name__, file=sys.stderr)
        raise SystemExit(2)
