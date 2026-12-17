#!/usr/bin/env python3
"""Fixed-purpose QTC administrator boundary.

``request-reconcile`` is an unprivileged client operation.  ``serve`` is only
valid from the independently installed trusted bundle and accepts one fixed
reconciliation request over the protected Unix socket.  This file never
accepts an arbitrary command, executable path, destination, environment or
privilege option.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

import dev_storage_policy as p
from dev_storage_r01_live_policy import load
from qualification_cli import render_snapshot, with_guidance
import qualification_trust_capsule as qtc


TRUSTED_ROOT = qtc.TRUST_ROOT


def _require_installed_entrypoint() -> None:
    current = Path(__file__).resolve()
    if not current.is_relative_to(TRUSTED_ROOT) or current.is_relative_to(Path.home()):
        raise qtc.QTCError("QTC_TRUSTED_ENTRYPOINT_REQUIRED")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("request-reconcile", "serve"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        qli_policy, qli_digest = load()
        if args.command == "serve":
            _require_installed_entrypoint()
            qtc.serve_admin(qli_policy, qli_digest)
            return 0
        result = qtc.request_reconciliation(qli_policy, qli_digest)
    except (qtc.QTCError, OSError, ValueError, TypeError, KeyError) as exc:
        result = {"schema_version": qtc.RESPONSE_VERSION, "status": "BLOCKED",
                  "reason_codes": [str(exc) or "QTC_ADMIN_REQUEST_BLOCKED"],
                  "execution_authorization": False, "production_access": False,
                  "sanitized": True}
        result = with_guidance(result)
    if args.command == "request-reconcile":
        result = with_guidance(result)
    if args.json:
        print(p.canonical(result).decode())
    else:
        render_snapshot(result, title="QTC Administrator Reconciliation",
                        subtitle="Fixed-purpose protected operation", rows=(
            ("Status", result.get("status", "BLOCKED")),
            ("Effects", ", ".join(result.get("effects") or []) or "none"),
            ("Reason codes", ", ".join(result.get("reason_codes") or []) or "none"),
        ))
    return 0 if result.get("status") in {"RECONCILED", "VALID"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
