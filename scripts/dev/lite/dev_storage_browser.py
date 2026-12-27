#!/usr/bin/env python3
"""Opt-in managed mocked-browser producer. Retains protected run-local evidence.

This writer does not grant storage lifecycle authority. No historical adoption,
cleanup, live runtime, promotion or raw HAR publication.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import uuid

import dev_storage_policy as p
import dev_storage_child_session as children
import dev_storage_retained_reports as retained
from dev_storage_authority import reject_tracked, workspace_identity
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
from dev_storage_planning import now_utc
from dev_storage_receipts import atomic_record, lock, reason
from docs_scratch_lifecycle import _git_identity, _process_identity

NAMESPACE = ".pocketlab-dev/browser-runs"
VERSION = "pocketlab-lite.managed-browser-run/v1"


def terminal_receipt(owner, exit_code, child_terminal_digest):
    """Original owner terminal constructor shared with exact R03 finalization.

    An interrupted wrapper never claims that the workload succeeded merely
    because a child drain record survives.
    """
    return {
        "schema_version": VERSION, "record_type": "terminal",
        "producer_id": owner["producer_id"], "run_id": owner["run_id"],
        "owner_digest": p.digest(owner), "completed_at": now_utc(),
        "outcome": ("interrupted" if exit_code is None else
                    "success" if exit_code == 0 else "failed"),
        "exit_code": exit_code, "child_terminal_digest": child_terminal_digest,
        "reference_complete": False, "execution_authorization": False,
    }


def qualification_tmpdir(root, owned):
    """Use the validated short qualification scratch for browser temp files.

    Chromium creates a Unix socket below its temporary profile.  Keeping that
    profile below a long checkout path can exceed the kernel socket pathname
    limit even when the managed output itself is bounded.  The real-producer
    adapter validates the qualification scratch before invoking this process;
    accept its runner-scoped name as the transport boundary and retain the
    direct producer name for existing callers.  Repeat the ownership and
    boundary checks here because this is the writer's process boundary.
    """
    # The qualification runner's explicit, independently validated scratch
    # takes precedence over the general developer temporary root.  The latter
    # is commonly set by Taskfile and may intentionally point below the
    # checkout; allowing it to shadow the runner value made the producer
    # reject an otherwise valid isolated qualification fixture.
    configured = (os.environ.get("POCKETLAB_P4_QUALIFICATION_TMPDIR")
                  or os.environ.get("POCKETLAB_DEV_TMPDIR"))
    if configured is None:
        return owned / "tmp"
    scratch = Path(configured)
    root = Path(root).resolve()
    try:
        if not scratch.is_absolute() or scratch.is_symlink():
            raise p.PolicyError("P4_BROWSER_SCRATCH_INVALID")
        scratch = scratch.resolve(strict=True)
        if (not scratch.is_dir() or scratch == root
                or scratch.is_relative_to(root)
                or scratch.is_relative_to(Path("/mnt"))
                or scratch.is_relative_to(Path("/data"))):
            raise p.PolicyError("P4_BROWSER_SCRATCH_INVALID")
        with absolute_dir(scratch) as fd:
            require_private(fd)
            try:
                os.mkdir(owned.name, 0o700, dir_fd=fd)
            except FileExistsError:
                pass
            with relative_dir(fd, owned.name, private=True):
                pass
    except (OSError, ValueError, p.PolicyError) as exc:
        raise p.PolicyError("P4_BROWSER_SCRATCH_INVALID") from exc
    return scratch / owned.name


@contextmanager
def managed_run(root, *, view=None):
    """Allocate a new root; never adopt an existing run or overwrite metadata."""
    root = Path(root)
    from dev_storage_admission import require_if_selected, notify_many, complete, recheck, tool_paths
    configured = os.environ.get("POCKETLAB_P4_QUALIFICATION_TMPDIR") or os.environ.get("POCKETLAB_DEV_TMPDIR")
    paths = [root / NAMESPACE, *tool_paths(npm=True)]
    if configured:
        paths.append(Path(configured))
    run = uuid.uuid4().hex
    if view:
        view.event("Check browser capacity and admission")
    reservation = require_if_selected(root, "browser", paths, scope=run, recovery=True)
    if view:
        view.reservation(reservation)
    source = _git_identity(root)
    reject_tracked(root / NAMESPACE)
    # The lifecycle authority later reuses the same developer-storage parent.
    # Keep the complete namespace private from its first creation; a public
    # ``.pocketlab-dev`` parent would make an otherwise valid P3 admission
    # fail and would expose producer-owned metadata to sibling users.
    with absolute_dir(root) as repo, relative_dir(
            repo, NAMESPACE, create=True, private=True) as namespace:
        require_private(namespace)
        os.mkdir(run, 0o700, dir_fd=namespace)
        os.fsync(namespace)
        with relative_dir(namespace, run, private=True) as owned:
            with lock(owned):
                process = _process_identity(os.getpid()) or {}
                owner = {
                    "schema_version": VERSION, "record_type": "owner",
                    "p4_summary_contract": "pocketlab-lite.p4-completion-summary/v1",
                    "child_session_contract": children.VERSION,
                    "producer_id": "browser-tests", "run_id": run,
                    "source_commit": source["head_sha"],
                    "workspace_digest": workspace_identity(root, repo),
                    "root_identity_digest": p.digest(identity(owned)),
                    "created_at": now_utc(), "pid": os.getpid(),
                    "process_start_identity": process.get("start_identity"),
                    "reference_complete": False, "execution_authorization": False,
                }
                atomic_record(owned, "owner.json", owner, schema="p4-browser-run")
                for name in ("tmp", "reports"):
                    os.mkdir(name, 0o700, dir_fd=owned)
                os.fsync(owned)
            binding = None
            if reservation.get("reservation_id"):
                from dev_storage_p5_recovery import bind_owner
                binding = bind_owner(root, reservation["reservation_id"], run)
            recheck(root, "browser", reservation, paths, scope=run)
            with lock(owned):
                if binding is not None:
                    from dev_storage_browser_recovery import check_locator
                    check_locator(root, binding, owned)
                result = {"exit_code": None, "child_terminal_digest": None}
                try:
                    yield root / NAMESPACE / run, result
                except BaseException:
                    # A failed context must not publish a successful derivative.
                    result["exit_code"] = None
                    raise
                finally:
                    # A crash leaves an owner record without a terminal receipt.
                    # A terminal receipt does not establish child quiescence.
                    receipt = terminal_receipt(owner, result["exit_code"], result["child_terminal_digest"])
                    status = receipt["outcome"]
                    atomic_record(owned, "terminal.json", receipt, schema="p4-browser-run")
                    if view:
                        view.receipt("Browser terminal receipt recorded", status, receipt=receipt)
                    quiescent = False
                    if status == "success" and result["child_terminal_digest"] is not None:
                        try:
                            children.verified_terminal(owned, run, result["child_terminal_digest"])
                            quiescent = True
                        except (OSError, ValueError, KeyError, TypeError):
                            pass
                    if root == p.ROOT:
                        try:
                            retained.publish(root, "browser-tests", run, p.digest(receipt),
                                             quiescence="session_observed" if quiescent else "unresolved")
                        except (OSError, ValueError, KeyError, TypeError):
                            print("WARNING P4 retained report observation unavailable", file=sys.stderr)
                    if quiescent and root == p.ROOT:
                        try:
                            from dev_storage_summary_authority import publish_completion_summary
                            publish_completion_summary(root, "browser-tests", run)
                        except (OSError, ValueError, KeyError, TypeError):
                            print("WARNING P4 completion summary not published; original evidence preserved", file=sys.stderr)
                        try:
                            from dev_storage_report_authority import publish_report_tree
                            publish_report_tree(root, "browser-tests", run)
                        except (OSError, ValueError, KeyError, TypeError):
                            print("WARNING P4 sanitized report tree not published; original evidence preserved", file=sys.stderr)
                    drained = quiescent
                    if not drained and result["child_terminal_digest"] is not None:
                        try:
                            terminal = children.verified_drain(owned, run, result["child_terminal_digest"])
                            drained = (status == "interrupted" or
                                       terminal["exit_code"] == result["exit_code"])
                        except (OSError, ValueError, KeyError, TypeError):
                            pass
                    notify_many(root, "browser", "browser-summaries", "browser-report-trees")
                    if drained and binding is not None:
                        from dev_storage_browser_recovery import check_locator, publish_ready
                        check_locator(root, binding, owned)
                        publish_ready(owned, binding)
            # Admission is always acquired outside the run lease.
            if view:
                view.receipt("Browser session drain", "verified" if drained else "unresolved", drained=drained)
            if drained:
                complete(root, "browser", reservation, receipt, scope=run,
                         stage="browser:finalization", paths=paths)
                if view:
                    view.settled(reservation)


def main(argv=None):
    import argparse
    cli = argparse.ArgumentParser(description=__doc__)
    formats = cli.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("json", "rich", "text"))
    formats.add_argument("--json", action="store_const", dest="format", const="json")
    cli.add_argument("--interactive", action="store_true")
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
    # Fixed mocked lane; no caller-selected executable, root or live URL.
    root = p.ROOT
    try:
        with managed_run(root, view=view) as (owned, result):
            tmpdir = qualification_tmpdir(root, owned)
            env = os.environ.copy()
            for key in ("POCKETLAB_HARNESS_BROWSER_BRIDGE", "LITE_QUALIFICATION_BROWSER_BRIDGE",
                        "POCKETLAB_SKIP_WEB_SERVER", "LITE_BASE_URL"):
                env.pop(key, None)
            env.update({
                "POCKETLAB_MANAGED_BROWSER_RUN_ID": owned.name,
                "VITE_POCKETLAB_MOCKS": "1", "LITE_E2E_MODE": "mocked",
                "LITE_FRONTEND_URL": "http://127.0.0.1:5173",
                "TMPDIR": str(tmpdir), "TMP": str(tmpdir),
                "TEMP": str(tmpdir),
            })
            if view:
                view.event("Browser scratch selected", "verified")
                view.event("Run mocked desktop and mobile Playwright projects")
            code = children.run_child(owned, result,
                [str(root / "node_modules/.bin/playwright"), "test",
                 "--config=playwright.managed.config.ts",
                 "tests/e2e/lite-mocked.spec.ts",
                 "--project=mocked-desktop", "--project=mocked-mobile"],
                cwd=root, env=env, native_to_stderr=args.format == "json",
            )
            print("Managed browser run:", owned.name, file=sys.stderr if args.format == "json" else sys.stdout)
        if args.format == "json":
            print(p.canonical({"run_id": owned.name, "exit_code": code,
                               "execution_authorization": False}).decode())
        elif view:
            view.show("Managed browser", view.context.get("receipt", {}))
        return code if code is not None and code >= 0 else 2
    except (OSError, p.PolicyError, ValueError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        if view:
            view.show("Managed browser", {"status": "interrupted" if isinstance(exc, KeyboardInterrupt) else "blocked",
                                         "reason_codes": [reason(exc)]})
        if args.format == "json":
            print(p.canonical({"status": "blocked", "reason_codes": [reason(exc)],
                               "execution_authorization": False}).decode())
        print("Managed browser blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
