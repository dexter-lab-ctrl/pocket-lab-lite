#!/usr/bin/env python3
"""Own one Playwright documentation run and finalize only its scratch root."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from typing import Sequence


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
sys.path.insert(0, str(SCRIPT_DIR))
import docs_scratch_lifecycle as lifecycle  # noqa: E402
import dev_storage_child_session as children  # noqa: E402


def _playwright_namespace() -> Path:
    helper = SCRIPT_DIR / "dev-scratch.sh"
    result = subprocess.run(
        ["bash", str(helper), "path", "playwright"],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
        env=os.environ.copy(),
    )
    if result.returncode != 0:
        detail = result.stderr.strip()[:240]
        raise lifecycle.LifecycleSafetyError(detail or "unable to allocate documentation scratch namespace")
    namespace = Path(result.stdout.strip()).resolve()
    if namespace.name != "playwright" or not namespace.is_dir() or namespace.is_symlink():
        raise lifecycle.LifecycleSafetyError("documentation scratch helper returned an unexpected namespace")
    return namespace


def _forward_signal(child: subprocess.Popen[bytes], signum: int, manifest: dict) -> None:
    if child.poll() is not None:
        return
    identity = lifecycle._process_identity(child.pid)
    expected = next(
        (
            row
            for row in manifest.get("owned_subprocesses", [])
            if row.get("role") == "playwright" and row.get("pid") == child.pid
        ),
        None,
    )
    if (
        identity
        and expected
        and identity.get("identity_reliable")
        and identity.get("start_identity") == expected.get("start_identity")
        and identity.get("process_group_id") == child.pid
    ):
        os.killpg(child.pid, signum)
    else:
        child.send_signal(signum)


def main(argv: Sequence[str] | None = None) -> int:
    # P4 lifecycle accounting measures the producer-owned state before archive
    # admission.  Keep directories created by Playwright and its reporters
    # private even when the parent Codex/CI process uses a permissive umask.
    # This is a producer-local hardening measure; it does not make filesystem
    # accounting a kernel-enforced boundary.
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="playwright.docs.config.ts")
    args, passthrough = parser.parse_known_args(argv)

    # Pass the configured path through the lifecycle helper without resolving
    # it first; a symlinked override must fail closed rather than silently
    # becoming an external scratch root.
    configured_root = lifecycle.configured_scratch_root(REPO_ROOT)
    from dev_storage_admission import require_if_selected, notify_many, complete, recheck, tool_paths
    import uuid
    run_id = uuid.uuid4().hex
    storage_paths = [configured_root, REPO_ROOT / ".pocketlab-dev/validation/docs-scratch", *tool_paths(npm=True)]
    reservation = require_if_selected(REPO_ROOT, "docs", storage_paths, scope=run_id, recovery=True)
    namespace = _playwright_namespace()
    manifest = lifecycle.create_run(REPO_ROOT, scratch_root=configured_root, require_child_containment=True, reserved_run_id=run_id)
    manifest_path = Path(manifest["manifest_path"])
    run_root = Path(manifest["owned_scratch_path"])
    persistent_evidence = Path(manifest["persistent_evidence_path"])
    persistent_reports = Path(manifest["persistent_reports_path"])
    persistent_diagnostics = Path(manifest["persistent_diagnostics_path"])
    binding = None
    if reservation.get("reservation_id"):
        from dev_storage_docs_recovery import DocsOwner
        from dev_storage_p5_recovery import bind_owner
        DocsOwner(REPO_ROOT).capture_owner(run_id)
        binding = bind_owner(REPO_ROOT, reservation["reservation_id"], run_id, producer="docs")
    child: subprocess.Popen[bytes] | None = None
    interrupted_signal: int | None = None
    previous = {}
    result = {}

    def handle(signum: int, _frame) -> None:
        nonlocal interrupted_signal
        if interrupted_signal is None:
            interrupted_signal = signum
        if child is not None:
            _forward_signal(child, signum, manifest)

    def on_start(process) -> None:
        nonlocal child
        child = process
        lifecycle.register_process(manifest_path, role="playwright", pid=child.pid)
        manifest["owned_subprocesses"] = [{"role": "playwright", **(lifecycle._process_identity(child.pid) or {})}]
        for signum in (signal.SIGINT, signal.SIGTERM):
            previous[signum] = signal.signal(signum, handle)

    try:
        if os.environ.get("POCKETLAB_SKIP_DOCS_WEB_SERVER"):
            lifecycle.update_server_ownership(manifest_path, "external")
        else:
            lifecycle.update_server_ownership(manifest_path, "managed-or-reused")

        environment = os.environ.copy()
        environment.update(
            {
                "POCKETLAB_DEV_TMPDIR": str(manifest["scratch_root"]),
                "POCKETLAB_DOCS_RUN_ID": str(manifest["run_id"]),
                "POCKETLAB_DOCS_RUN_MANIFEST": str(manifest_path),
                "POCKETLAB_DOCS_RUN_SCRATCH": str(run_root),
                "POCKETLAB_DOCS_RUN_TMPDIR": str(run_root),
                "POCKETLAB_DOCS_RUN_EVIDENCE": str(persistent_evidence),
                "POCKETLAB_DOCS_RUN_REPORTS": str(persistent_reports),
                "POCKETLAB_DOCS_RUN_DIAGNOSTICS": str(persistent_diagnostics),
                "TMPDIR": str(run_root),
                "TMP": str(run_root),
                "TEMP": str(run_root),
            }
        )
        command = [
            "npx",
            "--no-install",
            "playwright",
            "test",
            f"--config={args.config}",
            *passthrough,
        ]
        # The P4 Standard producer profile is an actual, bounded documentation
        # publication lane.  It deliberately exercises one desktop/mobile
        # documentation test while retaining the same MkDocs server,
        # Playwright browser, ownership records and sanitized projections used
        # by the normal producer.  The full documentation suite remains a
        # separate validation surface and is never silently represented here.
        if os.environ.get("POCKETLAB_P4_REAL_CASE") == "docs":
            command.extend([
                "--grep",
                "documentation portal navigation, theme, search, and accessibility",
            ])
        recheck(REPO_ROOT, "docs", reservation, storage_paths, scope=run_id)
        raw_status = children.run_child(persistent_evidence, result, command,
                                        cwd=REPO_ROOT, env=environment, on_start=on_start)
    except BaseException:
        # The child supervisor owns its signal/timeout handling. Missing
        # containment leaves both scratch and persistent evidence protected.
        try:
            receipt = lifecycle.finalize_run(manifest_path, outcome="startup-failure", exit_code=2)
            notify_many(REPO_ROOT, "docs")
            print("DOCS_TEST_CLEANUP " + json.dumps({
                "run_id": receipt.get("run_id"),
                "test_status": receipt.get("test_outcome", {}).get("status"),
                "test_exit_code": receipt.get("test_outcome", {}).get("exit_code"),
                "cleanup_status": receipt.get("cleanup", {}).get("status"),
                "diagnostics_preserved": receipt.get("diagnostics_preserved"),
            }, sort_keys=True))
        except (lifecycle.LifecycleSafetyError, OSError) as cleanup_error:
            print(f"WARNING documentation startup scratch retained: {cleanup_error}", file=sys.stderr)
        raise
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)
    if raw_status is None:
        raw_status = 2

    status = 128 + interrupted_signal if interrupted_signal is not None else (raw_status if raw_status >= 0 else 128 + -raw_status)
    outcome = "interrupted" if interrupted_signal is not None else ("success" if status == 0 else "failed")
    shutdown = {"signalled": [], "remaining": [], "unresolved": []}
    shutdown_verified = False
    try:
        shutdown = lifecycle.stop_owned_processes(manifest_path)
        shutdown_verified = not shutdown.get("remaining") and not shutdown.get("unresolved")
    except (lifecycle.LifecycleSafetyError, OSError) as exc:
        print(f"WARNING owned documentation process shutdown was not established: {exc}", file=sys.stderr)
    try:
        receipt = lifecycle.finalize_run(
            manifest_path,
            outcome=outcome,
            exit_code=status,
            signal_number=interrupted_signal,
        )
        try:
            import dev_storage_retained_reports as retained
            import dev_storage_policy as storage_policy
            retained.publish(REPO_ROOT, lifecycle.PRODUCER, receipt["run_id"],
                             storage_policy.digest(receipt),
                             quiescence=("docs_cleanup_observed" if (receipt.get("cleanup") or {}).get("removed_owned_scratch") is True
                                         else "unresolved"))
        except (OSError, ValueError, KeyError, TypeError, ImportError):
            print("WARNING P4 retained documentation report observation unavailable", file=sys.stderr)
        if receipt.get("lifecycle_state") == "completed" and (receipt.get("cleanup") or {}).get("removed_owned_scratch") is True:
            try:
                from dev_storage_summary_authority import publish_completion_summary
                publish_completion_summary(REPO_ROOT, lifecycle.PRODUCER, receipt["run_id"])
            except (OSError, ValueError, KeyError, TypeError):
                print("WARNING P4 completion summary not published; original evidence preserved", file=sys.stderr)
            try:
                from dev_storage_report_authority import publish_report_tree
                publish_report_tree(REPO_ROOT, lifecycle.PRODUCER, receipt["run_id"])
            except (OSError, ValueError, KeyError, TypeError):
                print("WARNING P4 sanitized report tree not published; original evidence preserved", file=sys.stderr)
        drained = False
        if shutdown_verified and result.get("child_terminal_digest"):
            try:
                from dev_storage_fs import absolute_dir
                with absolute_dir(persistent_evidence) as evidence_fd:
                    terminal = children.verified_drain(evidence_fd, run_id, result["child_terminal_digest"])
                    drained = terminal["exit_code"] == raw_status
            except (OSError, ValueError, KeyError, TypeError):
                pass
        if drained:
            if binding is not None:
                import dev_storage_policy as storage_policy
                try:
                    adapter = DocsOwner(REPO_ROOT)
                    with adapter.open_run(REPO_ROOT, binding) as fd:
                        adapter.publish_ready(fd, binding)
                except (OSError, ValueError, KeyError, TypeError):
                    # Never turn an unproven cleanup disposition into a
                    # successful reservation settlement or change test exit.
                    drained = False
                    print("WARNING R03 documentation finalization unproven", file=sys.stderr)
            if drained:
                complete(REPO_ROOT, "docs", reservation, receipt, scope=run_id,
                         stage="docs:finalization", paths=storage_paths)
        print(
            "DOCS_TEST_CLEANUP "
            + json.dumps(
                {
                    "run_id": receipt.get("run_id"),
                    "test_status": receipt.get("test_outcome", {}).get("status"),
                    "test_exit_code": receipt.get("test_outcome", {}).get("exit_code"),
                    "cleanup_status": receipt.get("cleanup", {}).get("status"),
                    "diagnostics_preserved": receipt.get("diagnostics_preserved"),
                    "owned_process_shutdown": {
                        "signalled_count": len(shutdown.get("signalled", [])),
                        "remaining_count": len(shutdown.get("remaining", [])),
                        "unresolved_count": len(shutdown.get("unresolved", [])),
                    },
                },
                sort_keys=True,
            )
        )
    except (lifecycle.LifecycleSafetyError, OSError) as exc:
        # Cleanup is a distinct outcome.  Never replace the original
        # Playwright exit status with a cleanup result.
        print(f"WARNING documentation scratch retained: {exc}", file=sys.stderr)
    notify_many(REPO_ROOT, "docs", "docs-summaries", "docs-report-trees")
    return status


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, lifecycle.LifecycleSafetyError) as exc:
        print(f"ERROR documentation test lifecycle: {exc}", file=sys.stderr)
        raise SystemExit(2)
