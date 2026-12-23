#!/usr/bin/env python3
"""Independently administered QTC containment observation service.

The observer runs under its own protected identity and writes one short-lived
signed observation to the fixed run directory.  It does not launch producer
commands, change network policy or accept a candidate-selected output path.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os
import stat

import dev_storage_policy as p
from dev_storage_r01_live_policy import load, require_complete_qli_policy
import qualification_containment_enforcement as enforcement
import qualification_containment_launcher as launcher
import qualification_trust_capsule as qtc


def _private_key(path: Path, owner: int):
    if path.is_symlink() or not path.is_file():
        raise qtc.QTCError("QTC_CONTAINMENT_KEY_UNAVAILABLE")
    info = path.stat()
    if (info.st_uid != owner or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise qtc.QTCError("QTC_CONTAINMENT_KEY_CUSTODY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(path.read_bytes())
    except ImportError as exc:
        raise qtc.QTCError("QTC_SIGNATURE_VERIFICATION_UNAVAILABLE") from exc
    except (OSError, TypeError, ValueError) as exc:
        raise qtc.QTCError("QTC_CONTAINMENT_KEY_INVALID") from exc


def _public_hex(key) -> str:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def observe_once() -> dict:
    qli_policy, qli_digest = load()
    require_complete_qli_policy(qli_policy)
    qtc_policy, qtc_digest, checked = qtc.load_provisioning_policy(qli_policy, qli_digest,
                                                                    Path(qli_policy["checkout"]),
                                                                    allow_administrator=True)
    service = checked["services"]["containment_observer"]
    if os.geteuid() != service["uid"]:
        raise qtc.QTCError("QTC_CONTAINMENT_OBSERVER_UID_REQUIRED")
    containment = checked["containment"]
    namespace_path = Path(containment["network_namespace_path"])
    if namespace_path != enforcement.NAMESPACE_PATH:
        raise qtc.QTCError("QTC_CONTAINMENT_NAMESPACE_PATH_CHANGED")
    namespace_path_identity = enforcement.namespace_identity(namespace_path)
    launcher_path = Path(containment["launcher"])
    launcher_digest = qtc._file_digest(launcher_path)
    if launcher_digest != containment["launcher_sha256"]:
        raise qtc.QTCError("QTC_CONTAINMENT_LAUNCHER_CHANGED")
    namespace = qtc._namespace_identity()
    if namespace != containment["network_namespace"] or namespace != namespace_path_identity:
        raise qtc.QTCError("QTC_CONTAINMENT_NETWORK_NAMESPACE_CHANGED")
    readback = enforcement.readback(
        allowed_hosts=containment["allowed_hosts"],
        expected_digest=containment["enforcement_config_sha256"],
        # systemd has already placed this independent observer in the fixed
        # namespace.  Passing the path would require nsenter/CAP_SYS_ADMIN;
        # the identity checks above prove that the current namespace is the
        # administrator-owned path before direct nftables readback.
        namespace_path=None,
        expected_bindings=containment["destination_bindings"],
    )
    cgroup_identity = qtc._cgroup_identity(Path(containment["cgroup_parent"]))
    if cgroup_identity != containment["cgroup_identity"]:
        raise qtc.QTCError("QTC_CONTAINMENT_CGROUP_CHANGED")
    run_id = os.environ.get("POCKETLAB_QLI_RUN_ID", "")
    if not qtc._hex(run_id, 32):
        raise qtc.QTCError("QTC_RUN_ID_REQUIRED")
    now = datetime.now(timezone.utc)
    # This short-lived legacy record is written by the independent observer,
    # not by the producer.  In run-bound mode its digest is deliberately not a
    # standing policy pin; the signed QTC observation below is the freshness
    # and exact-run authority consumed by qualification_egress.
    egress = qli_policy["egress"]
    structural_digest = p.digest(readback)
    probe = launcher.request_behavioral_probe(
        qli_policy, qli_digest, qtc_policy, qtc_digest, run_id)
    # The launcher can only provide the application and structural dimensions;
    # native denial evidence is independently observed below.  Validate the
    # provisional shape without treating the deliberately unobserved native
    # section as final evidence.
    dimensions = qtc._validate_containment_dimensions(
        probe.get("evidence_dimensions"), require_native_observed=False)
    independent_native = enforcement.observe_effective_denials(
        allowed_hosts=containment["allowed_hosts"],
        expected_bindings=containment["destination_bindings"],
        expected_digest=containment["enforcement_config_sha256"],
    )
    native = dimensions["effective_native_enforcement"]
    if (native.get("status") == "observed"
            and (independent_native["status"] != native["status"]
                 or any(independent_native[key] != native[key] for key in (
                     "destination_denial_observed", "dns_denial_observed",
                     "production_route_denial_observed")))):
        raise qtc.QTCError("QTC_CONTAINMENT_NATIVE_OBSERVATION_DISAGREEMENT")
    dimensions["effective_native_enforcement"] = independent_native
    # The signed observation is admitted only after the independent native
    # readback has replaced the provisional section and passed the strict
    # final validator.
    qtc._validate_containment_dimensions(dimensions)
    probe["dns_contained"] = independent_native["dns_denial_observed"] is True
    probe["destination_restriction"] = independent_native["destination_denial_observed"] is True
    probe["production_isolation"] = independent_native["production_route_denial_observed"] is True
    if (probe["network_namespace"] != namespace
            or probe["cgroup_identity"] != cgroup_identity
            or probe["resource_scope_digest"] != containment["resource_scope_digest"]
            or not all(probe[key] is True for key in (
                "child_processes_contained", "descendants_contained",
                "approved_connectivity", "dns_contained", "redirects_contained",
                "destination_restriction", "host_isolation", "production_isolation",
                "resource_scope_observed"))
            or dimensions["configured_policy"]["network_namespace"] != namespace
            or any(dimensions["application_behavior"][key] is not True for key in
                   dimensions["application_behavior"]) or any(
                       dimensions["effective_native_enforcement"][key] is not True
                       for key in ("destination_denial_observed", "dns_denial_observed",
                                   "production_route_denial_observed"))):
        raise qtc.QTCError("QTC_CONTAINMENT_BEHAVIORAL_BINDING_INVALID")
    observation = {
        "schema_version": "pocketlab-lite.qtc-containment-observation/v1",
        "observation_id": __import__("secrets").token_hex(16),
        "run_id": run_id,
        "host_identity": qtc._host_identity(),
        "network_namespace": namespace,
        "network_namespace_path": str(namespace_path),
        "cgroup_identity": cgroup_identity,
        "launcher_sha256": launcher_digest,
        "enforcement_config_sha256": containment["enforcement_config_sha256"],
        "policy_digest": qtc_digest,
        "qli_policy_digest": qli_digest,
        "observed_at": qtc._utc(now),
        "fresh_until": qtc._utc(now + timedelta(seconds=containment["freshness_seconds"])),
        "freshness_seconds": containment["freshness_seconds"],
        "allowed_hosts": sorted(containment["allowed_hosts"]),
        "destination_bindings": readback["destination_bindings"],
        "observation_level": "behaviorally_observed",
        "behavioral_evidence": {
            "status": "observed",
            "probe_id": probe["probe_id"],
            "run_id": probe["run_id"],
            "qtc_policy_digest": probe["qtc_policy_digest"],
            "qli_policy_digest": probe["qli_policy_digest"],
            "network_namespace": probe["network_namespace"],
            "cgroup_identity": probe["cgroup_identity"],
            "resource_scope_digest": probe["resource_scope_digest"],
            "destination_bindings_digest": p.digest(readback["destination_bindings"]),
            "observed_at": qtc._utc(now),
            "structural_readback_digest": structural_digest,
            "child_processes_contained": probe["child_processes_contained"],
            "descendants_contained": probe["descendants_contained"],
            "approved_connectivity": probe["approved_connectivity"],
            "dns_contained": probe["dns_contained"],
            "redirects_contained": probe["redirects_contained"],
            "destination_restriction": probe["destination_restriction"],
            "host_isolation": probe["host_isolation"],
            "production_isolation": probe["production_isolation"],
            "resource_scope_observed": probe["resource_scope_observed"],
            "evidence_dimensions": dimensions,
        },
        "child_processes_contained": probe["child_processes_contained"],
        "dns_contained": probe["dns_contained"],
        "redirects_contained": probe["redirects_contained"],
        "production_access": False,
        "resource_scope_digest": containment["resource_scope_digest"],
        "observer_uid": service["uid"],
        "observer_key_id": containment["observer_key_id"],
        "signature": "",
        "sanitized": True,
    }
    key_path = checked["paths"]["state_root"] / "keys" / "containment-observer.key"
    key = _private_key(key_path, service["uid"])
    if _public_hex(key) != containment["observer_public_key"]:
        raise qtc.QTCError("QTC_CONTAINMENT_KEY_PIN_CHANGED")
    observation["signature"] = base64.urlsafe_b64encode(
        key.sign(p.canonical(qtc._signed_body(observation)))).decode("ascii").rstrip("=")
    output = checked["paths"]["containment_record"]
    qtc._atomic_write(output, observation, owner=service["uid"], mode=0o644)
    attestation = {
        "schema_version": "pocketlab-lite.qli-egress-attestation/v1",
        "policy_digest": egress["policy_digest"],
        "network_namespace": namespace,
        "cgroup_identity": cgroup_identity,
        "launcher_sha256": launcher_digest,
        "status": "active",
        "observation_level": "behaviorally_observed",
        "child_processes_contained": True,
        "dns_contained": True,
        "redirects_contained": True,
        "observed_at": observation["observed_at"],
        "run_id": run_id,
    }
    qtc._atomic_write(Path(egress["attestation_path"]), attestation,
                      owner=service["uid"], mode=0o644)
    return {"status": "BEHAVIORALLY_OBSERVED", "observation_id": observation["observation_id"],
            "run_id": run_id, "observation_digest": p.digest(observation),
            "behavioral_observation": "observed",
            "production_access": False, "sanitized": True}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("observe",))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = observe_once()
    except (qtc.QTCError, OSError, ValueError, TypeError, KeyError) as exc:
        result = {"status": "BLOCKED", "reason_code": str(exc) or "QTC_CONTAINMENT_BLOCKED",
                  "production_access": False, "sanitized": True}
    if args.json:
        print(p.canonical(result).decode())
    else:
        print("QTC containment observation:", result.get("status", "BLOCKED"))
        if result.get("reason_code"):
            print("Reason:", result["reason_code"])
    return 0 if result.get("status") in {"STRUCTURAL_OBSERVED", "BEHAVIORALLY_OBSERVED"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
