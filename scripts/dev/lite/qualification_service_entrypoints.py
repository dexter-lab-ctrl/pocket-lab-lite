#!/usr/bin/env python3
"""Fixed QTC service entrypoints for the protected bundle.

Each command selects one existing service implementation and derives all
endpoints and key locations from the external QL-I/QTC policy.  There is no
arbitrary module, command, path or environment dispatch here.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from dev_storage_r01_live_policy import load, require_complete_qli_policy


def _context():
    import qualification_trust_capsule as qtc
    policy, digest = load()
    require_complete_qli_policy(policy)
    qtc_policy, _, checked = qtc.load_provisioning_policy(
        policy, digest, Path(policy["checkout"]))
    return policy, digest, checked


def run(command: str) -> None:
    policy, digest, checked = _context()
    keys = checked["paths"]["state_root"] / "keys"
    if command == "signer":
        from qualification_independent_authority import serve
        authority = policy["authority"]
        serve(policy, digest, ledger_path=Path(authority["ledger_path"]),
              socket_path=Path(authority["signer_socket"]),
              key_paths={name: keys / (name + ".key")
                         for name in ("promotion", "recovery", "evidence")})
        return
    if command == "runtime-observer":
        from qualification_runtime_readback import serve
        authority = policy["authority"]
        serve(policy, digest, socket_path=Path(authority["runtime_observer_socket"]),
              key_path=keys / "runtime-observer.key")
        return
    if command == "producer-reviewer":
        from qualification_producer_review import serve
        serve(policy, digest, socket_path=Path(checked["services"]["producer_reviewer"]["socket"]))
        return
    if command == "credential-custodian":
        from qualification_credentials import serve
        serve()
        return
    if command == "delegated-authority":
        from qualification_delegated_authority import serve
        serve()
        return
    if command == "containment-observer":
        from qualification_containment_observer import observe_once
        result = observe_once()
        print(result)
        return
    if command == "c3":
        from dev_storage_anchor_service import open_database, serve
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        import os
        import stat
        c3 = policy["c3"]
        if os.geteuid() != int(checked["services"]["c3"]["uid"]):
            raise ValueError("QTC_C3_SERVICE_UID_REQUIRED")
        state_dir = Path(c3["ledger_path"]).parent
        ledger = open_database(state_dir, c3["workspace"], initialize=False)
        runtime = policy["runtime"]
        ledger.configure_transition_review({
            "repository": policy["repository"],
            "branch": policy["branch"],
            "candidate_commit": policy["source_head"],
            "candidate_tree": policy["source_tree"],
            "baseline_commit": runtime["baseline_sha"],
            "workspace_identity": policy["workspace"],
            "runtime_identity": policy["runtime_identity"],
            "target_identity": policy["target_identity"],
            "policy_digest": digest,
            "policy_revision": policy["policy_revision"],
            "authority_epoch": policy["authority_epoch"],
            "delegation_revision": policy["delegation_revision"],
            "resource_scope": policy["resource_scope"],
            "trusted_key_pins": policy["trusted_key_pins"],
            "reviewer_public_key": policy["authority"]["evidence_public_key"],
        })
        key_path = keys / "c3.key"
        if key_path.is_symlink() or not key_path.is_file():
            raise ValueError("QTC_C3_KEY_UNAVAILABLE")
        info = key_path.stat()
        if (info.st_uid != os.geteuid() or info.st_nlink != 1
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise ValueError("QTC_C3_KEY_CUSTODY_INVALID")
        raw = key_path.read_bytes()
        if len(raw) != 32:
            raise ValueError("QTC_C3_KEY_INVALID")
        key = Ed25519PrivateKey.from_private_bytes(raw)
        if key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex() != checked["services"]["c3"]["public_key"]:
            raise ValueError("QTC_C3_KEY_PIN_CHANGED")
        # Root is used only for the fixed enrollment/readback operation.  The
        # service still authenticates the configured executor through
        # SO_PEERCRED and never grants root prepare/commit access.
        serve(ledger, key, Path(c3["socket"]), int(c3["client_uid"]),
              allow_administrator_read=True)
        return
    raise ValueError("QTC_SERVICE_ENTRYPOINT_INVALID")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("signer", "runtime-observer", "producer-reviewer",
                                              "credential-custodian", "delegated-authority",
                                              "containment-observer", "c3"))
    args = parser.parse_args(argv)
    try:
        run(args.command)
        return 0
    except (OSError, ValueError, TypeError, KeyError, RuntimeError) as exc:
        print("QTC service blocked:", str(exc) or type(exc).__name__, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
