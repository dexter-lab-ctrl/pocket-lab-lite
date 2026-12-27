"""R03 shared P5 recovery protocol; never grants execution or lifecycle authority.

Only code-owned adapters may reopen terminal evidence. The admission slot remains
the sole settlement journal; no caller supplies a terminal, path or proof to CLI.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re

import dev_storage_policy as p
import dev_storage_reservation as reservations
import dev_storage_child_session as children
from dev_storage_receipts import exists, record, reason
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private
from dev_storage_authority import workspace_identity

ROUTE = "browser-owner/v1"
ROUTES = {"browser": ROUTE, "source-package": "package-owner/v1",
          "cache-generation": "cache-owner/v1", "docs": "docs-owner/v1",
          "release-dry-run": "release-owner/v1", "coordinated-runtime": "runtime-owner/v1",
          "qualification-controller": "controller-owner/v1"}
VERSION = "p5-r03/v1"
ID = re.compile(r"^[a-f0-9]{32}$")
PENDING = ".next-reservation"


def release_version(version):
    return (isinstance(version, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", version)
            and p.safe_path(version) and version != "p4-developer-packages")


def invocation_scope(d):
    if d["route"] == "release-owner/v1":
        return [d["run_id"], d["boot"], d["pid"], d["start_ticks"]]
    return d["run_id"]


def wrapper_authorized(value):
    d = value["recovery"]
    if d["route"] != "release-owner/v1":
        return d["pid"] == os.getpid()
    # The fixed release CLI executes as a child of the original shell.
    # A supplied PID alone cannot authorize its normal owner callback.
    current = os.getppid()
    for _ in range(16):
        if current == d["pid"]:
            return True
        with open("/proc/" + str(current) + "/stat", "rb") as stream:
            raw = stream.read(8193)
        if len(raw) > 8192:
            break
        current = int(raw.rsplit(b")", 1)[1].split()[1])
        if current <= 1:
            break
    return False


def new_descriptor(value, scope):
    producer = value["producer"]
    if producer not in ROUTES:
        raise p.PolicyError("P5_R03_ROUTE_UNSUPPORTED")
    if producer == "release-dry-run":
        if (not isinstance(scope, list) or len(scope) != 4 or not release_version(scope[0])
                or scope[1] != children.boot_identity() or type(scope[2]) is not int
                or type(scope[3]) is not int):
            raise p.PolicyError("P5_R03_RELEASE_SCOPE_INVALID")
        run, boot, pid, ticks = scope
    else:
        pattern = r"[a-f0-9]{24}" if producer in {"coordinated-runtime", "qualification-controller"} else ID.pattern
        if not isinstance(scope, str) or not re.fullmatch(pattern, scope):
            raise p.PolicyError("P5_R03_ROUTE_UNSUPPORTED")
        run, boot, pid, ticks = scope, children.boot_identity(), os.getpid(), None
    owner = children.process(pid)
    if not owner or owner["zombie"] or pid <= 1 or (ticks is not None and ticks != owner["start_ticks"]):
        raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
    descriptor = {"version": VERSION, "route": ROUTES[producer], "run_id": run,
                  "boot": boot, "pid": pid, "start_ticks": owner["start_ticks"],
                  "owner_digest": None, "root_digest": None}
    if not wrapper_authorized({"recovery": descriptor}):
        raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
    return descriptor

def validate_descriptor(value):
    d = value["recovery"]
    if (d["version"] != VERSION or value["producer"] not in ROUTES
            or d["route"] != ROUTES[value["producer"]]
            or value["producer_id"] != reservations.canonical_producer(value["producer"])
            or value["scope"] != p.digest(invocation_scope(d))
            or (not release_version(d["run_id"]) if d["route"] == "release-owner/v1"
                else not re.fullmatch(r"[a-f0-9]{24}" if d["route"] in {"runtime-owner/v1", "controller-owner/v1"} else ID.pattern,
                                      d["run_id"]))
            or (d["owner_digest"] is None) != (d["root_digest"] is None)
            or (value["state"] == "completed" and d["owner_digest"] is None)):
        raise p.PolicyError("P5_R03_DESCRIPTOR_INVALID")


def binding_digest(value):
    return p.digest({k: v for k, v in value.items()
                     if k not in {"state", "terminal_digest", "retained_digest",
                                  "retained_allocation", "released_bytes", "released_inodes",
                                  "abandonment_digest"}})


def adapter(value, root=None):
    # Closed code-owned dispatch, not a user-configurable plugin registry.
    validate_descriptor(value)
    if value["recovery"]["route"] == ROUTE:
        import dev_storage_browser_recovery
        return dev_storage_browser_recovery
    if value["recovery"]["route"] in {"package-owner/v1", "cache-owner/v1"}:
        from dev_storage_artifact_recovery import PackageOwner, CacheOwner
        return (PackageOwner if value["producer"] == "source-package" else CacheOwner)(root)
    if value["recovery"]["route"] == "docs-owner/v1":
        from dev_storage_docs_recovery import DocsOwner
        return DocsOwner(root)
    if value["recovery"]["route"] == "release-owner/v1":
        from dev_storage_release_recovery import ReleaseOwner
        return ReleaseOwner(root)
    if value["recovery"]["route"] == "runtime-owner/v1":
        from dev_storage_runtime_recovery import RuntimeOwner
        return RuntimeOwner(root)
    if value["recovery"]["route"] == "controller-owner/v1":
        from dev_storage_controller_recovery import ControllerOwner
        return ControllerOwner(root)
    raise p.PolicyError("P5_R03_ROUTE_UNSUPPORTED")


def qualification_fence():
    from dev_storage_qualification_authority import current
    if (current() is not None or any(os.environ.get(k) is not None for k in
            ("POCKETLAB_P4_STANDARD_RESERVATION", "POCKETLAB_P4_REAL_CASE"))):
        raise p.PolicyError("P5_R03_P4_OWNER_REQUIRED")


def source_fence(root, value):
    if (value["source_head"] != reservations.git(root, "rev-parse", "HEAD")
            or value["source_tree"] != reservations.git(root, "rev-parse", "HEAD^{tree}")
            or value["policy_digest"] != p.digest(p.load_json(p.CONTRACT / "policy.json"))):
        raise p.PolicyError("P5_R03_SOURCE_OR_POLICY_CHANGED")


def gate_stable(root, fd, value):
    """Reopen the native slot location before a durable transition."""
    with absolute_dir(Path(root)) as repo:
        if workspace_identity(Path(root), repo) != value["workspace"]:
            raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
        with relative_dir(repo, reservations.DOMAIN) as again:
            require_private(again)
            if identity(again) != identity(fd):
                raise p.PolicyError("P5_R03_ADMISSION_ROOT_CHANGED")
    if reservations.current(fd, value["workspace"]) != value:
        raise p.PolicyError("P5_R03_RESERVATION_CHANGED")


def wrapper_active(value):
    d = value["recovery"]
    if children.boot_identity() != d["boot"]:
        raise p.PolicyError("P5_R03_BOOT_CHANGED")
    process = children.process(d["pid"])
    if process is not None and process["start_ticks"] != d["start_ticks"]:
        raise p.PolicyError("P5_R03_PID_REUSED")
    return process is not None and not process["zombie"]


def bind_owner(root, token, run, *, producer="browser"):
    """Bind the newly published owner/root before launching the workload."""
    qualification_fence()
    root = Path(root).absolute()
    with reservations.gate(root, resume_rollover=True) as (fd, workspace):
        value = reservations.current(fd, workspace)
        reservations.exact(value, producer, token, run)
        source_fence(root, value)
        reservations.fence_p3(root)
        d = value["recovery"]
        if (invocation_scope(d) != run or not wrapper_authorized(value)
                or not wrapper_active(value) or d["owner_digest"] is not None):
            raise p.PolicyError("P5_R03_OWNER_BINDING_INVALID")
        owner_adapter = adapter(value, root)
        with owner_adapter.open_run(root, value) as owned:
            owner_digest, root_digest = owner_adapter.owner_identity(owned, value)
            bound = {**value, "recovery": {**d, "owner_digest": owner_digest,
                                          "root_digest": root_digest}}
            owner_adapter.validate_owner(owned, bound)
            owner_adapter.check_locator(root, bound, owned)
            gate_stable(root, fd, value)
            reservations.publish(fd, bound)
            value = bound
        if value.get("coordination") is not None:
            import dev_storage_r04_coordination as r04
            r04.update_local_intent(root, value, state="local_published")
        return value


def failure_code(exc):
    if isinstance(exc, p.PolicyError):
        return reason(exc)
    if isinstance(exc, FileNotFoundError):
        return "P5_R03_EVIDENCE_MISSING"
    if isinstance(exc, PermissionError):
        return "P5_R03_EVIDENCE_ACCESS_BLOCKED"
    if isinstance(exc, OSError):
        return "P5_R03_IO_UNCERTAIN"
    return "P5_R03_EVIDENCE_MALFORMED"


def result(value, state, code, action, *, outcome=None):
    row = {"status": state, "reason_codes": [code], "next_action": action,
           "execution_authorization": False}
    if value is not None:
        row.update(reservation_id=value["reservation_id"], producer_id=value["producer_id"],
                   reservation_state=value["state"])
    if outcome is not None:
        row["producer_outcome"] = outcome
    return row


def pending_matches(fd, expected):
    if not exists(fd, PENDING):
        return False
    pending = record(fd, PENDING, "p5-producer-reservation", limit=32768)
    if pending != expected:
        raise p.PolicyError("P5_R03_PENDING_PUBLICATION_UNCERTAIN")
    return True


def terminal_outcome(owner_adapter, terminal):
    return (owner_adapter.outcome(terminal) if hasattr(owner_adapter, "outcome")
            else terminal["outcome"])


def settled_value(value, terminal):
    return {**value, "state": "completed", "terminal_digest": p.digest(terminal)}


def settle_locked(root, fd, value, *, normal_terminal=None, finalize_incomplete=False):
    """Admission gate is already exclusively held; take P3 then owner lease."""
    qualification_fence()
    source_fence(root, value)
    reservations.fence_p3(root)
    owner_adapter = adapter(value, root)
    if value["recovery"]["owner_digest"] is None:
        raise p.PolicyError("P5_R03_OWNER_BINDING_MISSING")
    active = wrapper_active(value)
    if normal_terminal is None:
        if active:
            raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")
    elif not hasattr(owner_adapter, "authorize_finalizer") and (not active or not wrapper_authorized(value)):
        raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
    with owner_adapter.open_run(root, value) as owned:
        if hasattr(owner_adapter, "authorize_finalizer"):
            owner_adapter.authorize_finalizer(owned, value, normal=normal_terminal is not None,
                allow_missing=finalize_incomplete and normal_terminal is None and value["state"] == "active")
        if (finalize_incomplete and normal_terminal is None and value["state"] == "active"
                and not exists(owned, owner_adapter.READY)):
            if exists(fd, PENDING) or not hasattr(owner_adapter, "finalize_incomplete"):
                raise p.PolicyError("P5_R03_INCOMPLETE_FINALIZATION_UNSUPPORTED")
            owner_adapter.check_locator(root, value, owned)
            gate_stable(root, fd, value)
            owner_adapter.finalize_incomplete(owned, value, root=root)
        terminal = owner_adapter.verified_ready(owned, value)
        # Full offline owner readback is intentionally outside status. Normal
        # owner callbacks already performed this proof before finalization.
        if normal_terminal is None and hasattr(owner_adapter, "verify_effects"):
            owner_adapter.verify_effects(owned, value)
        if normal_terminal is not None and normal_terminal != terminal:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        expected = settled_value(value, terminal)
        pending = pending_matches(fd, expected)
        owner_adapter.check_locator(root, value, owned)
        gate_stable(root, fd, value)
        if value["state"] == "completed":
            if value != expected or pending:
                raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
            # Persist the readback after an interruption following replacement.
            os.fsync(fd)
            return result(value, "completed", "P5_R03_ALREADY_SETTLED", "none",
                          outcome=terminal_outcome(owner_adapter, terminal))
        # Best-effort ordinary R01 dirty hint before the single slot transition.
        # Never manufactures allocation facts or authorizes artifact mutation.
        if normal_terminal is None:
            owner_adapter.notify(root)
        # The advisory notifier cannot change settlement authority. Recheck
        # both locations and the terminal before the actual slot transition.
        owner_adapter.check_locator(root, value, owned)
        gate_stable(root, fd, value)
        if owner_adapter.verified_ready(owned, value) != terminal:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        if pending_matches(fd, expected) != pending:
            raise p.PolicyError("P5_R03_PENDING_PUBLICATION_UNCERTAIN")
        source_fence(root, value)
        if wrapper_active(value) != active:
            raise p.PolicyError("P5_R03_WRAPPER_STATE_CHANGED")
        if hasattr(owner_adapter, "authorize_finalizer"):
            owner_adapter.authorize_finalizer(owned, value, normal=normal_terminal is not None)
        if pending:
            os.replace(PENDING, reservations.SLOT, src_dir_fd=fd, dst_dir_fd=fd)
            os.fsync(fd)
        else:
            reservations.publish(fd, expected)
        return result(expected, "completed", "P5_R03_SETTLED", "none",
                      outcome=terminal_outcome(owner_adapter, terminal))


def inspect(root):
    """Non-creating status; uncertainty never implies permission to settle."""
    root = Path(root).absolute()
    value = None
    try:
        qualification_fence()
        with reservations.gate(root, shared=True, allow_pending=True) as (fd, workspace):
            value = reservations.current(fd, workspace)
            if value is None:
                if fd is not None and exists(fd, PENDING):
                    raise p.PolicyError("P5_R03_PENDING_PUBLICATION_UNCERTAIN")
                return result(None, "none", "P5_R03_NO_RESERVATION", "none")
            if value["state"] == "completed" and not exists(fd, PENDING):
                return result(value, "completed", "P5_R03_ALREADY_SETTLED", "none")
            if value["state"] == "retained_incomplete":
                from dev_storage_p5_retained_incomplete import verify_recorded_retained
                verify_recorded_retained(root, value, fd=fd, workspace=workspace)
                return result(value, "retained_incomplete",
                              "P5_R03_ALREADY_RETAINED_INCOMPLETE", "none",
                              outcome="protected_incomplete")
            if value["state"] == "abandoned":
                from dev_storage_p5_abandonment import verify_recorded_abandonment
                if exists(fd, reservations.ABANDONMENT_PENDING):
                    raise p.PolicyError("P5_R03_ABANDONMENT_PUBLICATION_UNCERTAIN")
                verify_recorded_abandonment(fd, value)
                return result(value, "abandoned", "P5_R03_ALREADY_ABANDONED", "none")
            if "recovery" not in value:
                return result(value, "unresolved", "P5_R03_LEGACY_OR_UNSUPPORTED",
                              "producer_owner_review")
            source_fence(root, value)
            reservations.fence_p3(root)
            if wrapper_active(value):
                if exists(fd, PENDING):
                    raise p.PolicyError("P5_R03_PENDING_PUBLICATION_UNCERTAIN")
                return result(value, "active", "P5_R03_WRAPPER_ACTIVE", "wait")
            if value["recovery"]["owner_digest"] is None:
                raise p.PolicyError("P5_R03_OWNER_BINDING_MISSING")
            owner_adapter = adapter(value, root)
            with owner_adapter.open_run(root, value, shared=True) as owned:
                owner_adapter.validate_owner(owned, value)
                if not exists(owned, owner_adapter.READY):
                    if exists(fd, PENDING):
                        raise p.PolicyError("P5_R03_PENDING_PUBLICATION_UNCERTAIN")
                    owner_adapter.prove_stopped_incomplete(owned, value)
                    owner_adapter.check_locator(root, value, owned)
                    gate_stable(root, fd, value)
                    return result(value, "stopped_incomplete", "P5_R03_FINALIZATION_MISSING",
                                  "producer_owner_review")
                if hasattr(owner_adapter, "authorize_finalizer"):
                    owner_adapter.authorize_finalizer(owned, value, normal=False)
                terminal = owner_adapter.verified_ready(owned, value)
                pending_matches(fd, settled_value(value, terminal))
                owner_adapter.check_locator(root, value, owned)
                gate_stable(root, fd, value)
                return result(value, "terminal_ready", "P5_R03_TERMINAL_VERIFIED",
                              "explicit_reconcile", outcome=terminal_outcome(owner_adapter, terminal))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return result(value, "unresolved", failure_code(exc), "producer_owner_review")


def reconcile(root, token, *, finalize_incomplete=False):
    """Explicit exact-slot recovery; no evidence can be supplied by the caller."""
    root = Path(root).absolute()
    value = None
    try:
        qualification_fence()
        if not isinstance(token, str) or not ID.fullmatch(token):
            raise p.PolicyError("P5_R03_RESERVATION_ID_INVALID")
        with reservations.gate(root, allow_pending=True, resume_rollover=True) as (fd, workspace):
            value = reservations.current(fd, workspace)
            if not value or value["reservation_id"] != token:
                raise p.PolicyError("P5_R03_RESERVATION_CHANGED")
            if value["state"] == "abandoned":
                from dev_storage_p5_abandonment import verify_recorded_abandonment
                if exists(fd, reservations.ABANDONMENT_PENDING):
                    raise p.PolicyError("P5_R03_ABANDONMENT_PUBLICATION_UNCERTAIN")
                verify_recorded_abandonment(fd, value)
                return result(value, "abandoned", "P5_R03_ALREADY_ABANDONED", "none")
            if "recovery" not in value:
                raise p.PolicyError("P5_R03_LEGACY_OR_UNSUPPORTED")
            return settle_locked(root, fd, value, finalize_incomplete=finalize_incomplete)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        return result(value, "unresolved", failure_code(exc), "producer_owner_review")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    status_cli = sub.add_parser("status")
    formats = status_cli.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("json", "rich", "text"))
    formats.add_argument("--json", action="store_const", dest="format", const="json")
    status_cli.add_argument("--interactive", action="store_true")
    reconcile_parser = sub.add_parser("reconcile")
    reconcile_parser.add_argument("--reservation", required=True)
    reconcile_parser.add_argument("--finalize-incomplete", action="store_true")
    import sys as _sys
    selected = list(_sys.argv[1:] if argv is None else argv)
    task = False
    if selected and selected[0].startswith("--storage-task="):
        from storage_terminal import task_args
        selected, task = task_args(selected, selection=None)
    args = cli.parse_args(selected)
    args.storage_task = task
    view = None
    if getattr(args, "format", None) != "json" and (task or getattr(args, "format", None)
                                                    or getattr(args, "interactive", False)):
        from storage_terminal import select
        view = select(args, review=True)
    row = (inspect(p.ROOT) if args.command == "status" else
           reconcile(p.ROOT, args.reservation, finalize_incomplete=args.finalize_incomplete))
    if view:
        view.show("R03 / Producer recovery", row)
    else:
        print(p.canonical(row).decode())
    return 2 if row["status"] in {"unresolved", "stopped_incomplete"} else 0


if __name__ == "__main__":
    raise SystemExit(main())
