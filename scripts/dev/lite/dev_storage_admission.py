"""P5 capacity preflight and durable serialized admission for real producers."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

import dev_storage_policy as p
import dev_storage_capacity as capacity
from dev_storage_accounting_enforcement import standard_admission
from dev_storage_planning import now_utc
from dev_storage_adapters import LocalObservation
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private

PRODUCERS = frozenset({
    "docs", "browser", "qualification-controller", "coordinated-runtime",
    "release-dry-run", "source-package", "cache-generation",
})


def boundary_decision(boundary, *, peak_bytes, peak_inodes, reserve_bytes,
                      reserve_inodes, outstanding_bytes, outstanding_inodes):
    """Use the P4 application reservation formula for independently bound inputs.

    This pure decision is not a reservation. Outstanding amounts must be the
    *unconsumed* amount on this exact filesystem, not full historical peaks.
    No public CLI accepts caller-supplied reservation or capacity assertions.
    """
    values = (peak_bytes, peak_inodes, reserve_bytes, reserve_inodes,
              outstanding_bytes, outstanding_inodes)
    if any(type(x) is not int or x < 0 for x in values) or peak_bytes == 0 or peak_inodes == 0:
        return {"status": "blocked", "reason_codes": ["P5_PEAK_OR_RESERVATION_UNPROVEN"],
                "execution_authorization": False}
    try:
        result = standard_admission([boundary], required_bytes=peak_bytes,
            required_inodes=peak_inodes, protected_free_bytes=reserve_bytes,
            protected_free_inodes=reserve_inodes, outstanding_bytes=outstanding_bytes,
            outstanding_inodes=outstanding_inodes)
    except p.PolicyError:
        return {"status": "blocked", "reason_codes": ["P5_BOUNDARY_ADMISSION_BLOCKED"],
                "execution_authorization": False}
    return {"status": "proceed", "headroom_bytes": result["allocatable_bytes"] - peak_bytes,
            "headroom_inodes": result["allocatable_inodes"] - peak_inodes,
            "execution_authorization": False}


def physical_decision(policy, raw, at, *, peak_bytes, outstanding_bytes):
    """Separate physical backing decision; never add guest bytes to host bytes."""
    if raw["platform"] == "linux":
        return {"status": "proceed", "physical_host": "not_applicable", "reason_codes": []}
    row = raw.get("physical_host")
    if (raw["platform"] != "wsl2" or raw.get("physical_host_status") != "current"
            or not row or row.get("confidence") != "verified"
            or row.get("measurement_status") != "current"
            or not p.fresh(row.get("observed_at"), p.instant(at), policy["evidence_max_age_seconds"])
            or any(type(x) is not int or x < 0 for x in (peak_bytes, outstanding_bytes, row.get("free_bytes")))):
        return {"status": "blocked", "reason_codes": ["P5_PHYSICAL_CAPACITY_UNPROVEN"]}
    headroom = row["free_bytes"] - peak_bytes - outstanding_bytes
    budget = policy["budgets"]
    if headroom < budget["host_emergency_bytes"]:
        return {"status": "blocked", "reason_codes": ["P5_PHYSICAL_CAPACITY_INSUFFICIENT"]}
    return {"status": "warning" if headroom < budget["host_preferred_bytes"] else "proceed",
            "reason_codes": ["P5_PHYSICAL_PREFERRED_TARGET"] if headroom < budget["host_preferred_bytes"] else []}


def preflight(root, producer, paths=()):
    """Read-only admission explanation; no reservation is created."""
    from dev_storage_reservation import gate, current, assess
    from dev_storage_receipts import reason
    try:
        with gate(root, shared=True) as (fd, workspace):
            result = assess(root, producer, paths, active=current(fd, workspace))
        return {"producer": producer, **result}
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError) as exc:
        return {"producer": producer, "status": "blocked", "reason_codes": [reason(exc)],
                "reservation_created": False, "execution_authorization": False}


def require_if_selected(root, producer, paths=(), *, scope=None, recovery=False, predecessor=None):
    """Mandatory for actual repo entrypoints; isolated non-repository unit
    fixture calls keep existing P4 behavior unless explicitly selected.
    """
    from dev_storage_reservation import reserve, qualification_reservation
    if predecessor is not None and (producer != "qualification-controller" or not recovery
                                    or Path(root).absolute() != p.ROOT
                                    or "POCKETLAB_P4_STANDARD_RESERVATION" in os.environ):
        raise p.PolicyError("P5_RESERVATION_BINDING_INVALID")
    selected = os.environ.get("POCKETLAB_P5_PRODUCER_ADMISSION")
    if selected not in (None, "required"):
        raise p.PolicyError("P5_PRODUCER_ADMISSION_MODE_INVALID")
    if Path(root).absolute() != p.ROOT and selected is None:
        return {"producer": producer, "status": "unsupported",
                "reason_codes": ["P5_NON_REPOSITORY_FIXTURE"], "reservation_id": None,
                "execution_authorization": False}
    prior = qualification_reservation(Path(root).absolute(), producer, paths)
    if prior is not None:
        return prior
    extra = {} if predecessor is None else {"predecessor": predecessor}
    result = reserve(root, producer, paths, scope=scope, recovery=recovery, **extra)
    _observe_r02(root, producer, result, paths, scope=scope, event="admission")
    return result


def _observe_r02(root, producer, reservation, paths=(), *, scope=None, stage=None, event="transition"):
    """R02 is advisory telemetry; it must never change a producer outcome."""
    if Path(root).absolute() != p.ROOT:
        return None
    try:
        from dev_storage_r02_measurement import observe
        return observe(root, producer, reservation, paths, scope=scope, stage=stage, event=event)
    except Exception:
        return None


def recheck(root, producer, reservation, paths, *, scope=None, stage=None):
    from dev_storage_reservation import recheck as verify, qualification_reservation
    if reservation.get("qualification_reservation_id"):
        prior = qualification_reservation(Path(root).absolute(), producer, paths)
        if not prior or prior["qualification_reservation_id"] != reservation["qualification_reservation_id"]:
            raise p.PolicyError("P5_P4_RESERVATION_CHANGED")
        return prior
    if reservation.get("reservation_id"):
        measurement = _observe_r02(root, producer, reservation, paths, scope=scope,
                                   stage=stage, event="stage_recheck")
        return verify(root, producer, reservation["reservation_id"], paths, scope=scope,
                      stage=stage, measurement=measurement)
    return None


def approved_temporary_path(root, *, prepare=True):
    """Create and verify the private temp root used by managed producers.

    Generic process ``TMPDIR`` is deliberately not trusted for a managed
    source-package reservation.  The explicit Pocket Lab scratch root, or the
    repository-local default used by ``dev-scratch.sh``, must be a real private
    directory on the same native filesystem and mount as the repository.
    """
    root = Path(root).absolute()
    configured = os.environ.get("POCKETLAB_DEV_TMPDIR")
    if configured:
        candidate = Path(configured).expanduser()
        if not candidate.is_absolute():
            candidate = root / candidate
    else:
        candidate = root / ".pocketlab-dev" / "tmp"
    candidate = Path(os.path.abspath(os.fspath(candidate)))
    if (not candidate.is_absolute() or candidate == Path("/") or candidate == root
            or ".." in candidate.parts):
        raise p.PolicyError("P5_SOURCE_PACKAGE_TMPDIR_INVALID")
    package_namespace = root / ".pocketlab-dev" / "releases" / "p4-developer-packages"
    try:
        candidate.relative_to(package_namespace)
    except ValueError:
        pass
    else:
        raise p.PolicyError("P5_SOURCE_PACKAGE_TMPDIR_INVALID")
    for part in (candidate, *candidate.parents):
        if part == Path("/"):
            break
        if part.exists() and part.is_symlink():
            raise p.PolicyError("P5_SOURCE_PACKAGE_TMPDIR_ALIAS")
    try:
        if prepare:
            candidate.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(candidate, 0o700)
    except OSError as exc:
        raise p.PolicyError("P5_SOURCE_PACKAGE_TMPDIR_UNAVAILABLE") from exc
    try:
        with absolute_dir(root) as repo_fd, absolute_dir(candidate) as temp_fd:
            require_private(temp_fd)
            repo_identity = identity(repo_fd)
            temp_identity = identity(temp_fd)
            if (temp_identity["device"], temp_identity["mount"]) != (
                    repo_identity["device"], repo_identity["mount"]):
                raise p.PolicyError("P5_SOURCE_PACKAGE_TMPDIR_BACKING_CHANGED")
    except p.PolicyError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        raise p.PolicyError("P5_SOURCE_PACKAGE_TMPDIR_UNAVAILABLE") from exc
    return candidate


def source_package_prerequisites(root):
    """Resolve required Syft and temp custody before P5 admission.

    The assurance tool manager owns executable discovery and integrity.  This
    function is read-only with respect to the reservation and producer
    namespace; the only filesystem setup is the private approved temp root.
    """
    try:
        from security_assurance_toolchain import resolve_verified_tool
        syft_path, proof = resolve_verified_tool("syft")
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P5_SOURCE_PACKAGE_SYFT_UNAVAILABLE") from exc
    temporary_root = approved_temporary_path(root)
    return {"syft_path": syft_path, "syft_proof": proof,
            "temporary_root": temporary_root, "execution_authorization": False}


def tool_paths(*, npm=False, pip=False, temporary=False, root=None):
    """Resolve actual configured tool destinations; do not hardcode /tmp."""
    paths = []
    if npm:
        paths.append(Path(os.environ.get("npm_config_cache") or os.environ.get("NPM_CONFIG_CACHE") or str(Path.home() / ".npm")).expanduser())
    if pip:
        cache = Path(os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache"))
        paths.append(Path(os.environ.get("PIP_CACHE_DIR") or str(cache / "pip")).expanduser())
    if temporary:
        if root is not None:
            paths.append(approved_temporary_path(root))
        else:
            import tempfile
            paths.append(Path(tempfile.gettempdir()))
    return paths


def complete(root, producer, reservation, terminal, *, scope=None, stage=None, paths=()):
    from dev_storage_reservation import complete as finalize, recheck as verify
    authoritative_r03 = reservation.get("r03_binding_digest") is not None
    measurement = _observe_r02(root, producer, reservation, paths, scope=scope,
                               stage=stage, event="terminal")
    if stage is not None and reservation.get("reservation_id") and paths:
        try:
            verify(root, producer, reservation["reservation_id"], paths, scope=scope,
                   stage=stage, measurement=measurement)
        except p.PolicyError as exc:
            # Once an exact R03 terminal is available, a capacity/measurement
            # readback is advisory terminal telemetry. It must not prevent the
            # authoritative settlement; source, binding and filesystem changes
            # remain hard failures and are still enforced by finalize().
            advisory = {
                "P5_PRODUCER_CAPACITY_UNPROVEN",
                "P5_PHYSICAL_CAPACITY_UNPROVEN",
                "P5_PHYSICAL_CAPACITY_INSUFFICIENT",
                "P5_BOUNDARY_ADMISSION_BLOCKED",
                "P5_PEAK_OR_RESERVATION_UNPROVEN",
            }
            if not authoritative_r03 or str(exc) not in advisory:
                raise
    finalize(root, producer, reservation.get("reservation_id"), terminal, scope=scope)


def notify_many(root, *namespaces):
    """No producer outcome depends on a P5 convenience notification."""
    try:
        # Avoid loading the coordinator on legacy runs with no P5 state.
        with absolute_dir(Path(root)) as fd, relative_dir(fd, ".pocketlab-dev/storage-p5/dirty", private=True):
            pass
        from dev_storage_maintenance import notify
        for namespace in namespaces:
            notify(root, namespace)
    except Exception:
        # Advisory only; no lifecycle state or cleanup result is changed.
        return


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("preflight", "guard", "notify-release", "bind-release", "complete-release"))
    cli.add_argument("--producer", choices=sorted(PRODUCERS), default="release-dry-run")
    cli.add_argument("--reservation")
    cli.add_argument("--version")
    cli.add_argument("--caller-pid", type=int)
    args = cli.parse_args(argv)
    try:
        if args.command == "notify-release":
            notify_many(p.ROOT, "releases", "developer-packages")
            return 0
        if args.command in {"guard", "bind-release", "complete-release"}:
            from dev_storage_child_session import process, boot_identity
            if (not args.version or not p.safe_path(args.version) or "/" in args.version
                    or args.version == "p4-developer-packages" or not args.caller_pid
                    or args.caller_pid <= 1):
                raise p.PolicyError("P5_RELEASE_VERSION_INVALID")
            owner = process(args.caller_pid)
            if not owner or owner["zombie"]:
                raise p.PolicyError("P5_RELEASE_CALLER_UNAVAILABLE")
            # Require the declared shell to be an actual ancestor of this
            # invocation, not a caller-selected unrelated process.
            current = os.getppid()
            for _ in range(16):
                if current == args.caller_pid:
                    break
                with open("/proc/" + str(current) + "/stat", "rb") as stream:
                    raw = stream.read(8193)
                if len(raw) > 8192:
                    raise p.PolicyError("P5_RELEASE_CALLER_UNAVAILABLE")
                current = int(raw.rsplit(b")", 1)[1].split()[1])
                if current <= 1:
                    raise p.PolicyError("P5_RELEASE_CALLER_UNAVAILABLE")
            else:
                raise p.PolicyError("P5_RELEASE_CALLER_UNAVAILABLE")
            release_scope = [args.version, boot_identity(), args.caller_pid, owner["start_ticks"]]
        if args.command == "bind-release":
            from dev_storage_release_recovery import ReleaseOwner
            from dev_storage_p5_recovery import bind_owner
            from dev_storage_reservation import gate, current, exact
            with gate(p.ROOT, shared=True) as (fd, workspace):
                value = current(fd, workspace)
                exact(value, "release-dry-run", args.reservation, release_scope)
                if "recovery" not in value:
                    raise p.PolicyError("P5_R03_RELEASE_SCOPE_INVALID")
            ReleaseOwner(p.ROOT).capture_owner(release_scope)
            bind_owner(p.ROOT, args.reservation, release_scope, producer="release-dry-run")
            recheck(p.ROOT, "release-dry-run", {"reservation_id": args.reservation},
                    [p.ROOT / ".pocketlab-dev/releases" / args.version, p.ROOT / "dist",
                     *tool_paths(npm=True, temporary=True)], scope=release_scope)
            return 0
        if args.command == "complete-release":
            from dev_storage_fs import read_bounded
            from dev_storage_reservation import complete as finalize
            if not args.version or not p.safe_path(args.version) or "/" in args.version:
                raise p.PolicyError("P5_RELEASE_VERSION_INVALID")
            output = p.ROOT / ".pocketlab-dev/releases" / args.version
            with absolute_dir(output) as fd:
                with relative_dir(fd, ".dry-run-claim"):
                    pass
                checksum = read_bounded(fd, "checksums.txt", 65536, private=False)
            with absolute_dir(p.ROOT) as fd:
                canonical = read_bounded(fd, "checksums.txt", 4096, private=False)
            import hashlib
            from dev_storage_reservation import gate, current, exact, fence_p3
            from dev_storage_p5_recovery import wrapper_active, wrapper_authorized, source_fence
            from dev_storage_release_recovery import ReleaseOwner
            with gate(p.ROOT, shared=True) as (fd, workspace):
                value = current(fd, workspace)
                exact(value, "release-dry-run", args.reservation, release_scope)
                if "recovery" in value:
                    source_fence(p.ROOT, value)
                    fence_p3(p.ROOT)
                    if not wrapper_active(value) or not wrapper_authorized(value):
                        raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
                    adapter = ReleaseOwner(p.ROOT)
                    with adapter.open_run(p.ROOT, value) as owned:
                        adapter.capture_terminal(owned, value)
                        adapter.publish_ready(owned, value)
            notify_many(p.ROOT, "releases", "developer-packages")
            finalize(p.ROOT, "release-dry-run", args.reservation,
                     {"output_checksums": hashlib.sha256(checksum).hexdigest(),
                      "canonical_checksums": hashlib.sha256(canonical).hexdigest()}, scope=release_scope)
            return 0
        if args.command == "guard":
            if args.producer != "release-dry-run" or not args.version:
                raise p.PolicyError("P5_RELEASE_VERSION_INVALID")
            output = p.ROOT / ".pocketlab-dev/releases" / args.version
            if output.exists() or output.is_symlink():
                raise p.PolicyError("P5_RELEASE_OUTPUT_ALREADY_EXISTS")
            result = require_if_selected(p.ROOT, args.producer,
                [output, p.ROOT / "dist", *tool_paths(npm=True, temporary=True)],
                scope=release_scope, recovery=True)
            print(result["reservation_id"])
            return 0
        else:
            result = preflight(p.ROOT, args.producer, [p.ROOT / ".pocketlab-dev/releases"])
        print(p.canonical(result).decode())
        return 2 if result["status"] == "blocked" else 0
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError, IndexError) as exc:
        from dev_storage_receipts import reason
        print(p.canonical({"status": "blocked", "reason_codes": [reason(exc)],
                           "execution_authorization": False}).decode())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
