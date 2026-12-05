"""Common local/NAS provider admission. NAS has no default activation.

Activation is a separate explicit local operator action after infrastructure
qualification, with bounded capability probes on the exact configured mount.
It is not proof of server-side ACL/confidentiality or crash guarantees.
"""
from contextlib import contextmanager, ExitStack
import fcntl
import hashlib
import hmac
import os
from pathlib import Path
import uuid

import dev_storage_archive as archive
import dev_storage_policy as p
from dev_storage_fs import (absolute_dir, identity, require_private, open_member,
                            rename_noreplace, read_bounded)
from dev_storage_planning import check_id
from dev_storage_receipts import atomic_record, atomic_bytes, record, lock, exists

VERSION = "pocketlab-lite.dev-storage-nas-activation/v1"


@contextmanager
def nas_root(root, workspace, expected_mount):
    if not root or not expected_mount:
        raise p.PolicyError("P3_NAS_DISABLED")
    check_id(expected_mount)
    path, workspace = Path(root), Path(workspace)
    if (not path.is_absolute() or path == workspace or path.is_relative_to(workspace)
            or workspace.is_relative_to(path)):
        raise p.PolicyError("P3_ARCHIVE_ROOT_OVERLAP")
    with absolute_dir(path) as fd:
        require_private(fd)
        details = archive.mount_details(fd)
        if (details["filesystem"] not in archive.NAS_FS
                or details["mount_identity"] != expected_mount
                or not (path == details["mountpoint"] or path.is_relative_to(details["mountpoint"]))):
            raise p.PolicyError("P3_NAS_MOUNT_UNPROVEN")
        yield fd, archive.provider_identity(fd, path)


def signature(store, body):
    return hmac.new(store.key(), p.canonical(body), hashlib.sha256).hexdigest()


def activation_name(expected_mount):
    return "nas-activation-" + check_id(expected_mount) + ".json"


def activated(store, expected_mount, destination):
    envelope = record(store.domain, activation_name(expected_mount))
    if set(envelope) != {"activation", "mac"}:
        raise p.PolicyError("P3_NAS_AUTHORIZATION_BLOCKED")
    body = envelope["activation"]
    p.validate_schema("p3-nas-activation", body)
    if (body["mount_identity"] != expected_mount or body["destination_identity"] != destination
            or body["operator_uid"] != os.geteuid()
            or body["domain_identity"] != p.digest(identity(store.domain))
            or not isinstance(envelope["mac"], str)
            or not hmac.compare_digest(envelope["mac"], signature(store, body))):
        raise p.PolicyError("P3_NAS_AUTHORIZATION_BLOCKED")
    qualified = qualification(store, expected_mount, destination)
    if (p.digest(qualified) != body["qualification_id"] or qualified["probe_digest"] != body["probe_digest"]
            or qualified["qualification_digest"] != body["qualification_digest"]):
        raise p.PolicyError("P3_NAS_QUALIFICATION_UNPROVEN")
    return body


def probe(fd):
    """Small invocation-owned probe; retain its evidence, never adopt old files."""
    name = ".p3-provider-probe-" + uuid.uuid4().hex
    os.mkdir(name, 0o700, dir_fd=fd)
    os.fsync(fd)
    with open_member(fd, name, directory=True, private=True) as probe_fd:
        # Verify lock conflict via a distinct open description.
        with lock(probe_fd), open_member(fd, name, directory=True, private=True) as other:
            try:
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                fcntl.flock(other, fcntl.LOCK_UN)
                raise p.PolicyError("P3_NAS_LOCK_UNPROVEN")
        atomic_bytes(probe_fd, "first", b"Pocket Lab Lite provider probe")
        atomic_bytes(probe_fd, "second", b"Preserve existing destination")
        try:
            rename_noreplace(probe_fd, "first", probe_fd, "second")
        except p.PolicyError as exc:
            if str(exc) != "P3_DESTINATION_CONFLICT":
                raise
        else:
            raise p.PolicyError("P3_NAS_NOREPLACE_UNPROVEN")
        if read_bounded(probe_fd, "second") != b"Preserve existing destination":
            raise p.PolicyError("P3_NAS_NOREPLACE_UNPROVEN")
        rename_noreplace(probe_fd, "first", probe_fd, "published")
        os.mkdir("directory-first", 0o700, dir_fd=probe_fd)
        os.mkdir("directory-second", 0o700, dir_fd=probe_fd)
        try:
            rename_noreplace(probe_fd, "directory-first", probe_fd, "directory-second")
        except p.PolicyError as exc:
            if str(exc) != "P3_DESTINATION_CONFLICT":
                raise
        else:
            raise p.PolicyError("P3_NAS_NOREPLACE_UNPROVEN")
        with open_member(probe_fd, "directory-first", directory=True, private=True) as first:
            rename_noreplace(probe_fd, "directory-first", probe_fd, "directory-published")
            with open_member(probe_fd, "directory-published", directory=True, private=True) as published:
                if identity(first) != identity(published):
                    raise p.PolicyError("P3_NAS_NOREPLACE_UNPROVEN")
        os.fsync(probe_fd)
        os.fsync(fd)
        if read_bounded(probe_fd, "published") != b"Pocket Lab Lite provider probe":
            raise p.PolicyError("P3_NAS_READBACK_UNPROVEN")
        return p.digest([identity(probe_fd), name, "lock-noreplace-fsync-readback"])


def qualification_name(expected_mount):
    return "nas-qualification-" + check_id(expected_mount) + ".json"


def qualify_nas(store, root, workspace, expected_mount, qualification_digest, intent, at):
    """Explicitly authorized future capability probe, never an archive operation.

    The operator separately reviews the server-side authorization and privacy
    evidence. The local receipt binds that attestation to measured mount/probe
    facts. It cannot independently certify remote ACLs or crash guarantees.
    """
    check_id(qualification_digest)
    check_id(expected_mount)
    if intent != "qualify:nas:" + expected_mount + ":" + qualification_digest:
        raise p.PolicyError("P3_NAS_EXPLICIT_QUALIFICATION_REQUIRED")
    store.require_clear()
    store.stable()
    with nas_root(root, workspace, expected_mount) as (fd, destination), lock(fd):
        if exists(store.domain, qualification_name(expected_mount)):
            raise p.PolicyError("P3_NAS_QUALIFICATION_ALREADY_EXISTS")
        archive.provider_stable(fd, root, destination)
        config = p.load_json(p.CONTRACT / "policy.json")
        archive.require_capacity(fd, 1024 * 1024, config)
        evidence = probe(fd)
        archive.provider_stable(fd, root, destination)
        store.stable()
        body = {"schema_version": "pocketlab-lite.dev-storage-nas-qualification/v1",
                "mount_identity": expected_mount, "destination_identity": destination,
                "qualification_digest": qualification_digest, "probe_digest": evidence,
                "domain_identity": p.digest(identity(store.domain)),
                "operator_uid": os.geteuid(), "qualified_at": p.utc(at),
                "intent": "operator-reviewed-infrastructure-and-local-probe"}
        p.validate_schema("p3-nas-qualification", body)
        atomic_record(store.domain, qualification_name(expected_mount), store.seal(body))
        return {**body, "qualification_id": p.digest(body), "activation_status": "disabled"}


def qualification(store, expected_mount, destination):
    body = store.unseal(record(store.domain, qualification_name(expected_mount)))
    p.validate_schema("p3-nas-qualification", body)
    if (body["mount_identity"] != expected_mount or body["destination_identity"] != destination
            or body["operator_uid"] != os.geteuid() or body["domain_identity"] != p.digest(identity(store.domain))):
        raise p.PolicyError("P3_NAS_QUALIFICATION_UNPROVEN")
    return body


def authorize_nas(store, root, workspace, expected_mount, qualification_id, intent, at):
    """Separate exact activation; no capability probe or historical transfer."""
    check_id(qualification_id)
    check_id(expected_mount)
    if intent != "authorize:nas:" + expected_mount + ":" + qualification_id:
        raise p.PolicyError("P3_NAS_EXPLICIT_ACTIVATION_REQUIRED")
    store.require_clear()
    store.stable()
    if not exists(store.domain, qualification_name(expected_mount)):
        raise p.PolicyError("P3_NAS_QUALIFICATION_UNPROVEN")
    with nas_root(root, workspace, expected_mount) as (fd, destination), lock(fd):
        if exists(store.domain, activation_name(expected_mount)):
            raise p.PolicyError("P3_NAS_ACTIVATION_ALREADY_EXISTS")
        qualified = qualification(store, expected_mount, destination)
        config = p.load_json(p.CONTRACT / "policy.json")
        if (p.digest(qualified) != qualification_id
                or not p.fresh(qualified["qualified_at"], p.instant(at), config["evidence_max_age_seconds"])):
            raise p.PolicyError("P3_NAS_QUALIFICATION_STALE_OR_CHANGED")
        archive.provider_stable(fd, root, destination)
        archive.require_capacity(fd, 1024 * 1024, config)
        os.fsync(fd)
        body = {"schema_version": VERSION, "mount_identity": expected_mount,
                "destination_identity": destination, "qualification_digest": qualified["qualification_digest"],
                "qualification_id": qualification_id, "probe_digest": qualified["probe_digest"],
                "domain_identity": p.digest(identity(store.domain)),
                "operator_uid": os.geteuid(), "activated_at": p.utc(at),
                "intent": "operator-confirmed-infrastructure-and-probe"}
        p.validate_schema("p3-nas-activation", body)
        store.stable()
        atomic_record(store.domain, activation_name(expected_mount), {"activation": body, "mac": signature(store, body)})
        return body


@contextmanager
def provider(store, root, workspace, kind, expected_mount, *, mutate=False):
    with ExitStack() as stack:
        if kind == "local":
            fd, destination = stack.enter_context(archive.local_provider(root, workspace))
        elif kind == "nas":
            if not expected_mount:
                raise p.PolicyError("P3_NAS_AUTHORIZATION_BLOCKED")
            # A missing activation does not even open the mount.
            if not exists(store.domain, activation_name(expected_mount)):
                raise p.PolicyError("P3_NAS_AUTHORIZATION_BLOCKED")
            fd, destination = stack.enter_context(nas_root(root, workspace, expected_mount))
            activated(store, expected_mount, destination)
        else:
            raise p.PolicyError("P3_PROVIDER_UNSUPPORTED")
        if mutate:
            stack.enter_context(lock(fd))
            archive.provider_stable(fd, root, destination)
            if kind == "nas":
                activated(store, expected_mount, destination)
            os.fsync(fd)  # required semantics; no fallback
        yield fd, destination


def status(store, root, workspace, expected_mount):
    result = archive.nas_observation(root, expected_mount)
    result.update(implementation_available=True, configured=bool(root and expected_mount),
                  infrastructure_qualification="not_established", activation_status="disabled",
                  per_operation_authorization=False)
    if store is not None and root and expected_mount:
        try:
            if exists(store.domain, qualification_name(expected_mount)):
                with nas_root(root, workspace, expected_mount) as (_, destination):
                    qualified = qualification(store, expected_mount, destination)
                    result.update(infrastructure_qualification="operator_attested_and_probe_recorded",
                                  qualification_id=p.digest(qualified))
        except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
            pass
        try:
            with provider(store, root, workspace, "nas", expected_mount) as (_, destination):
                activation = activated(store, expected_mount, destination)
                result.update(enabled=True, activation_status="authorized",
                              infrastructure_qualification="operator_attested_and_probe_recorded",
                              reason="P3_EXPLICIT_PLAN_REQUIRED",
                              activation_digest=p.digest(activation))
        except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
            pass
    return result
