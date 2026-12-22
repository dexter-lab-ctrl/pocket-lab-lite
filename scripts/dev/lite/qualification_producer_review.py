#!/usr/bin/env python3
"""Independent QL-I readback for the real Q4 producer receipts.

The case runner owns generation and writes an unsigned draft.  This module is
the reviewer-side boundary: it reopens the exact draft, checks fresh Enhanced
producer evidence and preservation/resource observations, binds the review to
the current run and source, and obtains a purpose-limited signature from the
external authority.  A signature over an executor-selected digest alone is
never accepted.
"""
from __future__ import annotations

import argparse
import hashlib
import base64
from datetime import datetime, timedelta, timezone
import grp
from pathlib import Path
import pwd
import re
import secrets
import os
import socket
import stat
import struct

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, require_private
from dev_storage_receipts import atomic_record, exists, record
from qualification_independent_authority import (SignerClient, request_document,
                                                  verify_response)


CASES = {"Q4-005": "cache-github", "Q4-006": "cache-pypi"}
MAX_RECEIPT = 512 * 1024


class ReviewError(ValueError):
    pass


def _fail(code: str):
    raise ReviewError(code)


def _hex(value: object, length: int) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{%d}" % length, value) is not None


def _draft(output: Path, case: str, *, workspace_root: Path | None = None) -> dict:
    with absolute_dir(output) as fd:
        require_private(fd)
        body = record(fd, case + ".draft.json", limit=MAX_RECEIPT)
    if (body.get("case_id") != case or body.get("result") != "passed"
            or body.get("assurance_profile") != "enhanced"
            or body.get("assurance_classification") != "ENHANCED_REQUIRED"
            or body.get("evidence_payload_digest") != p.digest(body.get("evidence_payload"))):
        _fail("QLI_PRODUCER_DRAFT_NOT_FRESH_ENHANCED")
    payload = body.get("evidence_payload")
    if not isinstance(payload, dict):
        _fail("QLI_PRODUCER_EVIDENCE_INVALID")
    fixture = body.get("fixture_observation")
    resources = payload.get("resources")
    if (not isinstance(fixture, dict) or not isinstance(fixture.get("artifacts"), list)
            or not fixture["artifacts"] or not isinstance(fixture.get("preservation"), dict)
            or not isinstance(resources, dict)
            or not isinstance(payload.get("publication_observation"), dict)):
        _fail("QLI_PRODUCER_READBACK_INCOMPLETE")
    preservation = fixture["preservation"]
    if (not isinstance(preservation.get("before"), list)
            or not isinstance(preservation.get("after"), list)
            or preservation.get("before") != preservation.get("after")
            or payload.get("resource_observation") is None):
        _fail("QLI_PRODUCER_PRESERVATION_UNPROVED")
    if any(not isinstance(row, dict) or not _hex(row.get("run_id"), 32)
           or not _hex(row.get("content_digest"), 64)
           for row in fixture["artifacts"]):
        _fail("QLI_PRODUCER_ARTIFACT_IDENTITY_INVALID")
    # Reopen the actual producer namespace through the existing independent
    # P4 readback owner.  A local fixture row or a signature over its digest is
    # not sufficient evidence of a fresh protected artifact.
    try:
        from dev_storage_real_case import namespaces_for, preserved_artifacts, readback
        lane = CASES[case]
        runs = [row["run_id"] for row in fixture["artifacts"]]
        if workspace_root is None:
            _fail("QLI_PRODUCER_INDEPENDENT_READBACK_UNAVAILABLE")
        observed = readback(Path(workspace_root), lane, runs, body["source_head"])
        published = {key: value for key, value in fixture.items() if key != "preservation"}
        run_map = {definition[0]: {run} for definition, run in zip(namespaces_for(lane), runs)}
        if observed != published or preserved_artifacts(Path(workspace_root), lane, run_map) != preservation["before"]:
            _fail("QLI_PRODUCER_INDEPENDENT_READBACK_CHANGED")
        if len(runs) != len(namespaces_for(lane)):
            _fail("QLI_PRODUCER_INDEPENDENT_READBACK_INCOMPLETE")
    except ReviewError:
        raise
    except (OSError, KeyError, TypeError, ValueError) as exc:
        raise ReviewError("QLI_PRODUCER_INDEPENDENT_READBACK_UNAVAILABLE") from exc
    return body


def claims(policy: dict, run_id: str, case: str, body: dict, *, grant_id: str,
           reviewer_attestation: dict | None = None,
           p4_receipt_digest: str | None = None) -> dict:
    if case not in CASES or not _hex(run_id, 32):
        _fail("QLI_PRODUCER_REVIEW_SCOPE_INVALID")
    payload = body["evidence_payload"]
    artifact_digest = p.digest(body.get("fixture_observation"))
    if (body.get("source_head") is None or body.get("source_tree") is None
            or not _hex(body.get("source_head"), 40)
            or not _hex(body.get("source_tree"), 40)):
        _fail("QLI_PRODUCER_SOURCE_IDENTITY_INVALID")
    if not _hex(grant_id, 32):
        _fail("QLI_PRODUCER_GRANT_BINDING_INVALID")
    receipt_digest = p4_receipt_digest or p.digest(body)
    if not _hex(receipt_digest, 64):
        _fail("QLI_P4_RECEIPT_DIGEST_INVALID")
    result = {
        "case_id": case,
        # The independent QL-I authority signs the already authenticated P4
        # case receipt, not a parallel draft-only receipt.  The fallback keeps
        # this low-level claim helper compatible with isolated unit tests;
        # review() always supplies the native P4 receipt digest.
        "receipt_digest": receipt_digest,
        "artifact_digest": artifact_digest,
        "source_commit": body.get("source_head"),
        "source_tree": body.get("source_tree"),
        "run_id": run_id,
        "grant_id": grant_id,
        "target_identity": policy["target_identity"],
        "audit_identity": "qli-independent-producer-review",
    }
    if reviewer_attestation is not None:
        if not isinstance(reviewer_attestation, dict):
            _fail("QLI_PRODUCER_REVIEWER_OBSERVATION_INVALID")
        result["reviewer_attestation"] = reviewer_attestation
    return result


def p4_receipt_readback(policy: dict, run_id: str, case: str, output: Path) -> dict:
    """Reopen the native P4 signed receipt before creating a QL-I review.

    QL-I owns the purpose-specific independent evidence review, but it must
    not replace the existing P4 case receipt contract.  The P4 signer is
    external to this process; this function only verifies its receipt and
    reuses the existing P4 fixture verifier.  It intentionally validates one
    Q4 case at a time because Q4-005/Q4-006 are not a complete P4 aggregate.
    """
    if case not in CASES or not _hex(run_id, 32):
        _fail("QLI_P4_RECEIPT_SCOPE_INVALID")
    import dev_storage_case_evidence as cases
    from dev_storage_activation import binding_for_workspace
    from dev_storage_summary_authority import _integration_digest

    body = _draft(output, case, workspace_root=Path(policy["checkout"]))
    with absolute_dir(output) as fd:
        require_private(fd)
        if not exists(fd, case + ".signed.json"):
            _fail("QLI_P4_SIGNED_RECEIPT_REQUIRED")
        signed = record(fd, case + ".signed.json",
                        "p4-qualification-case-receipt", limit=MAX_RECEIPT)
    try:
        p.validate_schema("p4-qualification-case-receipt", signed)
        signed_body = signed["body"]
        catalog = cases.load_catalog()
        definitions = [row for row in catalog["cases"] if row["case_id"] == case]
        if len(definitions) != 1:
            _fail("QLI_P4_CASE_DEFINITION_CHANGED")
        definition = definitions[0]
        expected_binding = binding_for_workspace(
            policy["workspace"], "developer-tool-cache", _integration_digest(),
            ["archive", "recover"], artifact_class="managed-cache-generation-payload")
        expected_executor = hashlib.sha256(
            bytes.fromhex(policy["reviewer_public_key"])).hexdigest()
        if (signed_body != body
                or signed_body.get("case_id") != case
                or signed_body.get("qualification_run_id") != run_id
                or signed_body.get("source_head") != policy["source_head"]
                or signed_body.get("source_tree") != policy["source_tree"]
                or signed_body.get("binding") != expected_binding
                or signed_body.get("executor_id") != expected_executor
                or signed_body.get("definition_digest") != p.digest(definition)
                or signed_body.get("assurance_profile") != "enhanced"
                or signed_body.get("assurance_classification") != "ENHANCED_REQUIRED"):
            _fail("QLI_P4_SIGNED_RECEIPT_BINDING_INVALID")
        # This is the established P4 cryptographic verifier and fixture
        # verifier.  A digest-only envelope or the QLI custom review is not a
        # substitute for the native receipt.
        cases._verify(policy["reviewer_public_key"], signed["signature"], signed_body)
        cases.verify_fixture(signed_body, definition, expected_binding, catalog=catalog)
    except ReviewError:
        raise
    except (p.PolicyError, KeyError, TypeError, ValueError) as exc:
        raise ReviewError(str(exc) or "QLI_P4_SIGNED_RECEIPT_INVALID") from exc
    return {
        "status": "p4_signed_receipt_verified",
        "case_id": case,
        "receipt_digest": p.digest(signed),
        "receipt_schema": signed_body["schema_version"],
        "verifier": "dev_storage_case_evidence._verify+verify_fixture",
        "assembly_owner": "dev_storage_case_runner.assemble",
        "assembly_scope": "full-catalog-only; Q4-005/Q4-006 are not assembled alone",
        "production_access": False,
        "sanitized": True,
    }


def review(policy: dict, policy_digest: str, run_id: str, case: str,
           output: Path, binding: dict, *, signer: SignerClient | None = None,
           reviewer_attestation: dict | None = None) -> dict:
    if not isinstance(reviewer_attestation, dict):
        _fail("QLI_PRODUCER_REVIEWER_OBSERVATION_REQUIRED")
    body = _draft(output, case, workspace_root=Path(policy["checkout"]))
    if (body.get("qualification_run_id") != run_id
            or body.get("source_head") != binding.get("candidate_commit")
            or body.get("source_tree") != binding.get("candidate_tree")):
        _fail("QLI_PRODUCER_SOURCE_BINDING_CHANGED")
    p4_receipt = p4_receipt_readback(policy, run_id, case, output)
    artifact_digest = p.digest(body.get("fixture_observation"))
    seed = hashlib.sha256(("pocketlab-lite:qli-producer-evidence:" + run_id
                           + ":" + case + ":" + artifact_digest).encode()).hexdigest()
    expected_binding = {
        **binding,
        "purpose": "qualification-evidence",
        "capability": "producer-review",
        "artifact_identity": case,
        "artifact_digest": artifact_digest,
        "operation_id": seed[:32],
    }
    expected_claims = claims(policy, run_id, case, body,
                             grant_id=str(expected_binding["grant_identity"]),
                             reviewer_attestation=reviewer_attestation,
                             p4_receipt_digest=p4_receipt["receipt_digest"])
    expected_nonce = hashlib.sha256((seed + ":nonce").encode()).hexdigest()
    intent_path = output / (case + ".independent-signing-intent.json")
    request = None
    if intent_path.exists() or intent_path.is_symlink():
        with absolute_dir(output) as fd:
            intent = record(fd, case + ".independent-signing-intent.json", limit=MAX_RECEIPT)
        request = intent.get("request") if isinstance(intent, dict) else None
        if (not isinstance(request, dict)
                or intent.get("request_digest") != p.digest(request)
                or request.get("binding") != expected_binding
                or request.get("claims") != expected_claims
                or request.get("operation_id") != expected_binding["operation_id"]
                or request.get("nonce") != expected_nonce):
            _fail("QLI_PRODUCER_SIGNING_INTENT_CHANGED")
    else:
        evidence_binding = expected_binding
        request = request_document(
            purpose="evidence", binding=evidence_binding, claims=expected_claims,
            nonce=expected_nonce)
        with absolute_dir(output) as fd:
            require_private(fd)
            atomic_record(fd, case + ".independent-signing-intent.json",
                          {"schema_version": "pocketlab-lite.qli-producer-signing-intent/v1",
                           "case_id": case, "run_id": run_id, "request": request,
                           "request_digest": p.digest(request), "sanitized": True},
                          limit=MAX_RECEIPT)
    signer = signer or SignerClient(policy, policy_digest=policy_digest)
    result = signer.resume(request)
    evidence_binding = request["binding"]
    evidence_claims = request["claims"]
    receipt = result["receipt"]
    review = {
        "schema_version": "pocketlab-lite.qli-independent-producer-review/v1",
        "case_id": case, "qualification_run_id": run_id,
        "draft_digest": p.digest(body),
        "artifact_digest": receipt["artifact_digest"],
        "source_commit": body["source_head"], "source_tree": body["source_tree"],
        "fresh_generation": True, "enhanced": True,
        "preservation_readback": "independent_payload_readback",
        "resource_observation": "present",
        "resource_reservation": {
            "case_id": case,
            "scope_identity": body["evidence_payload"]["resources"]["scope_identity"],
            "observation_digest": p.digest(body["evidence_payload"]["resources"]),
            "observation": body["evidence_payload"]["resources"],
        },
        "p4_receipt": p4_receipt,
        "p4_receipt_digest": p4_receipt["receipt_digest"],
        "signer_response": result,
        "review_binding": evidence_binding,
        "sanitized": True,
    }
    return review


def reviewer_observation(policy: dict, run_id: str, case: str) -> dict:
    """Ask the fixed independent reviewer service to reopen the run artifacts."""
    if case not in CASES or not _hex(run_id, 32):
        _fail("QLI_PRODUCER_REVIEW_SCOPE_INVALID")
    import qualification_trust_capsule as qtc
    qtc_policy, _, checked = qtc.load_provisioning_policy(
        policy, p.digest(policy), Path(policy["checkout"]))
    service = checked["services"]["producer_reviewer"]
    request = {
        "schema_version": "pocketlab-lite.qtc-producer-review-request/v1",
        "operation": "review",
        "case_id": case,
        "run_id": run_id,
        "source_commit": policy["source_head"],
        "source_tree": policy["source_tree"],
        "policy_digest": p.digest(policy),
        "production_access": False,
    }
    response = qtc._socket_exchange(Path(service["socket"]), request,
                                     expected_uid=int(service["uid"]))
    if (not isinstance(response, dict)
            or set(response) != {"schema_version", "status", "case_id", "run_id",
                                 "attestation", "attestation_digest", "fresh_generation",
                                 "enhanced", "production_access", "sanitized"}
            or response["schema_version"] != "pocketlab-lite.qtc-producer-review-response/v1"
            or response["status"] != "observed" or response["case_id"] != case
            or response["run_id"] != run_id or response["fresh_generation"] is not True
            or response["enhanced"] is not True or response["production_access"] is not False
            or response["sanitized"] is not True):
        _fail("QLI_PRODUCER_REVIEWER_RESPONSE_INVALID")
    attestation = response["attestation"]
    qtc.verify_reviewer_attestation_record(policy, run_id, case, attestation)
    if response["attestation_digest"] != p.digest(attestation):
        _fail("QLI_PRODUCER_REVIEWER_RESPONSE_INVALID")
    return attestation


def _reviewer_key(path: Path, owner: int):
    if path.is_symlink() or not path.is_file():
        _fail("QLI_PRODUCER_REVIEWER_KEY_UNAVAILABLE")
    info = path.stat()
    if info.st_uid != owner or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600:
        _fail("QLI_PRODUCER_REVIEWER_KEY_CUSTODY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(path.read_bytes())
    except (ImportError, OSError, TypeError, ValueError) as exc:
        raise ReviewError("QLI_PRODUCER_REVIEWER_KEY_INVALID") from exc


def _reviewer_public_hex(key) -> str:
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _fresh_bundle_digests(qtc, checked: dict, bundle: dict, names: list[str]) -> dict:
    """Reopen the protected files at observation time; never echo the manifest."""
    root = checked["paths"]["trusted_root"] / "versions" / bundle["bundle_version"]
    observed = {}
    for name in names:
        path = root / name
        if (not path.is_relative_to(root) or path.is_symlink()
                or not path.is_file()):
            raise ReviewError("QLI_PRODUCER_ARTIFACT_SCOPE_INVALID")
        digest = qtc._file_digest(path)
        if digest != bundle["file_digests"].get(name):
            raise ReviewError("QLI_PRODUCER_ARTIFACT_CHANGED")
        observed[name] = digest
    return observed


def serve(policy: dict, policy_digest: str, *, socket_path: Path) -> None:
    """Serve only fixed run/case review readback under the reviewer UID."""
    import qualification_trust_capsule as qtc
    qtc_policy, _, checked = qtc.load_provisioning_policy(
        policy, policy_digest, Path(policy["checkout"]), allow_administrator=True)
    service = checked["services"]["producer_reviewer"]
    if os.geteuid() != int(service["uid"]):
        _fail("QLI_PRODUCER_REVIEWER_UID_REQUIRED")
    if socket_path.resolve(strict=False) != Path(service["socket"]):
        _fail("QLI_PRODUCER_REVIEWER_ENDPOINT_INVALID")
    key = _reviewer_key(checked["paths"]["state_root"] / "keys" / "producer-reviewer.key",
                        os.geteuid())
    if _reviewer_public_hex(key) != service["public_key"]:
        _fail("QLI_PRODUCER_REVIEWER_KEY_PIN_CHANGED")
    bundle = qtc.verify_trusted_bundle(qtc_policy, checked)
    if socket_path.exists() or socket_path.is_symlink():
        _fail("QLI_PRODUCER_REVIEWER_SOCKET_EXISTS")
    parent = socket_path.parent
    if (not parent.is_dir() or not stat.S_ISDIR(parent.stat().st_mode)
            or parent.stat().st_nlink < 2 or parent.stat().st_uid != os.geteuid()
            or stat.S_IMODE(parent.stat().st_mode) & 0o022):
        _fail("QLI_PRODUCER_REVIEWER_SOCKET_CUSTODY_INVALID")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as listener:
        listener.bind(str(socket_path))
        # The delegated authority is the only additional peer allowed to ask
        # for an artifact observation.  The unit grants this service the
        # delegated service group solely for this fixed socket ACL; peer UID
        # checking below remains mandatory.
        delegated_uid = int(checked["services"]["delegated_authority"]["uid"])
        try:
            delegated_account = pwd.getpwuid(delegated_uid)
            delegated_group = grp.getgrnam(
                qtc.SERVICE_ACCOUNTS["delegated_authority"])
        except KeyError:
            _fail("QLI_PRODUCER_REVIEWER_DELEGATED_GROUP_INVALID")
        if (delegated_account.pw_uid != delegated_uid
                or delegated_account.pw_gid != delegated_group.gr_gid):
            _fail("QLI_PRODUCER_REVIEWER_DELEGATED_GROUP_INVALID")
        os.chown(socket_path, service["uid"], delegated_group.gr_gid)
        os.chmod(socket_path, 0o660)
        listener.listen(4)
        while True:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(5)
                try:
                    _, uid, _ = struct.unpack("3i", connection.getsockopt(
                        socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i")))
                    if uid not in {int(policy["executor_uid"]),
                                   int(checked["services"]["delegated_authority"]["uid"])}:
                        continue
                    header = connection.recv(4)
                    if len(header) != 4:
                        continue
                    size = struct.unpack("!I", header)[0]
                    if not 0 < size <= 96 * 1024:
                        continue
                    raw = bytearray()
                    while len(raw) < size:
                        chunk = connection.recv(size - len(raw))
                        if not chunk:
                            raise ReviewError("QLI_PRODUCER_REVIEWER_REQUEST_INVALID")
                        raw.extend(chunk)
                    request = p.decode(bytes(raw))
                    if not isinstance(request, dict):
                        raise ReviewError("QLI_PRODUCER_REVIEWER_REQUEST_INVALID")
                    if request.get("operation") == "observe-artifacts":
                        expected = {"schema_version", "operation", "request_id", "policy_digest",
                                    "repository", "branch", "source_commit", "source_tree",
                                    "baseline_commit", "trusted_bundle_digest", "artifact_names",
                                    "production_access"}
                        names = request.get("artifact_names")
                        if (uid != int(checked["services"]["delegated_authority"]["uid"])
                                or set(request) != expected
                                or request["schema_version"] != "pocketlab-lite.qtc-artifact-observation-request/v1"
                                or not _hex(request["request_id"], 32)
                                or request["repository"] != qtc.REPOSITORY
                                or request["branch"] != qtc.BRANCH
                                or request["source_commit"] != policy["source_head"]
                                or request["source_tree"] != policy["source_tree"]
                                or request["baseline_commit"] != checked["candidate"]["baseline_commit"]
                                or request["policy_digest"] != policy_digest
                                or request["trusted_bundle_digest"] != bundle["approval_digest"]
                                or not isinstance(names, list) or names != sorted(set(names))
                                or not names or set(names) - set(bundle["file_digests"])
                                or any(not qtc._safe_relative(name) for name in names)
                                or request["production_access"] is not False):
                            raise ReviewError("QLI_PRODUCER_ARTIFACT_OBSERVATION_REQUEST_INVALID")
                        artifact_digests = _fresh_bundle_digests(qtc, checked, bundle, names)
                        now = datetime.now(timezone.utc)
                        manifest = {
                            "schema_version": "pocketlab-lite.qtc-artifact-observation/v1",
                            "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
                            "candidate_commit": request["source_commit"],
                            "candidate_tree": request["source_tree"],
                            "baseline_commit": request["baseline_commit"],
                            "artifact_digests": artifact_digests,
                            "trusted_bundle_digest": bundle["approval_digest"],
                            "policy_revision": qtc_policy["policy_revision"],
                            "authority_epoch": qtc_policy["authority_epoch"],
                            "delegation_revision": qtc_policy["delegation_revision"],
                            "observed_at": qtc._utc(now),
                            "fresh_until": qtc._utc(now + timedelta(minutes=15)),
                            "observer_key_id": service["unit"],
                            "observation_digest": "", "signature": "",
                            "production_access": False,
                            "qualification_execution": "not_started", "sanitized": True,
                        }
                        manifest["observation_digest"] = p.digest(
                            {key: value for key, value in manifest.items()
                             if key not in {"signature", "observation_digest"}})
                        manifest["signature"] = base64.urlsafe_b64encode(
                            key.sign(p.canonical({key: value for key, value in manifest.items()
                                                  if key != "signature"}))).decode("ascii").rstrip("=")
                        qtc._atomic_write(qtc.ARTIFACT_MANIFEST_PATH, manifest,
                                          owner=service["uid"], mode=0o644)
                        response = {
                            "schema_version": "pocketlab-lite.qtc-artifact-observation-response/v1",
                            "status": "observed", "request_id": request["request_id"],
                            "manifest_digest": p.digest(manifest),
                            "artifact_digests": artifact_digests,
                            "production_access": False, "sanitized": True,
                        }
                    else:
                        expected = {"schema_version", "operation", "case_id", "run_id",
                                    "source_commit", "source_tree", "policy_digest", "production_access"}
                        if (uid != int(policy["executor_uid"])
                                or set(request) != expected
                                or request["schema_version"] != "pocketlab-lite.qtc-producer-review-request/v1"
                                or request["operation"] != "review" or request["case_id"] not in CASES
                                or not _hex(request["run_id"], 32)
                                or request["source_commit"] != policy["source_head"]
                                or request["source_tree"] != policy["source_tree"]
                                or request["policy_digest"] != policy_digest
                                or request["production_access"] is not False):
                            raise ReviewError("QLI_PRODUCER_REVIEWER_REQUEST_INVALID")
                        run_root = Path(policy["evidence_root"]) / "qli-runs" / request["run_id"]
                        output = run_root / request["case_id"] / "output"
                        body = _draft(output, request["case_id"], workspace_root=Path(policy["checkout"]))
                        fixture = body["fixture_observation"]
                        attestation = {
                            "schema_version": "pocketlab-lite.qtc-producer-review-attestation/v1",
                            "case_id": request["case_id"], "run_id": request["run_id"],
                            "source_commit": body["source_head"], "source_tree": body["source_tree"],
                            "draft_digest": p.digest(body),
                            "artifact_digest": p.digest(fixture),
                            "resource_observation_digest": p.digest(body["evidence_payload"]["resources"]),
                            "preservation_digest": p.digest(fixture["preservation"]),
                            "reviewer_identity": "qtc-producer-reviewer",
                            "reviewer_key_id": service["unit"],
                            "observed_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                            "production_access": False, "signature": "", "sanitized": True,
                        }
                        attestation["signature"] = base64.urlsafe_b64encode(
                            key.sign(p.canonical({key: value for key, value in attestation.items()
                                                  if key != "signature"}))).decode("ascii").rstrip("=")
                        response = {
                            "schema_version": "pocketlab-lite.qtc-producer-review-response/v1",
                            "status": "observed", "case_id": request["case_id"], "run_id": request["run_id"],
                            "attestation": attestation, "attestation_digest": p.digest(attestation),
                            "fresh_generation": True, "enhanced": True, "production_access": False,
                            "sanitized": True,
                        }
                    encoded = p.canonical(response)
                    connection.sendall(struct.pack("!I", len(encoded)) + encoded)
                except (ReviewError, OSError, TypeError, ValueError, KeyError):
                    continue


def write_review(output: Path, value: dict) -> None:
    with absolute_dir(output) as fd:
        require_private(fd)
        atomic_record(fd, value["case_id"] + ".independent-review.json", value,
                      limit=MAX_RECEIPT)


def read_review(policy: dict, policy_digest: str, output: Path, case: str,
                binding: dict, run_id: str) -> dict:
    # Reopen the producer namespace again during recovery.  The stored review
    # is not allowed to stand in for current resource and preservation
    # evidence when a stage was interrupted before its durable checkpoint.
    body = _draft(output, case, workspace_root=Path(policy["checkout"]))
    with absolute_dir(output) as fd:
        require_private(fd)
        value = record(fd, case + ".independent-review.json", limit=MAX_RECEIPT)
    p4_receipt = p4_receipt_readback(policy, run_id, case, output)
    if (value.get("schema_version") != "pocketlab-lite.qli-independent-producer-review/v1"
            or value.get("case_id") != case or value.get("qualification_run_id") != run_id
            or value.get("source_commit") != binding.get("candidate_commit")
            or value.get("source_tree") != binding.get("candidate_tree")
            or value.get("fresh_generation") is not True or value.get("enhanced") is not True
            or value.get("draft_digest") != p.digest(body)
            or value.get("artifact_digest") != p.digest(body.get("fixture_observation"))
            or not isinstance(value.get("p4_receipt"), dict)
            or value.get("p4_receipt_digest") != p4_receipt["receipt_digest"]
            or value.get("p4_receipt", {}).get("receipt_digest") != p4_receipt["receipt_digest"]):
        _fail("QLI_PRODUCER_REVIEW_BINDING_INVALID")
    response = value.get("signer_response")
    request = response.get("request") if isinstance(response, dict) else None
    raw_response = response.get("response") if isinstance(response, dict) else None
    review_binding = value.get("review_binding")
    if not isinstance(request, dict) or not isinstance(raw_response, dict) or not isinstance(review_binding, dict):
        _fail("QLI_PRODUCER_REVIEW_SIGNATURE_BINDING_INVALID")
    if (request.get("binding") != review_binding
            or request.get("claims", {}).get("run_id") != run_id
            or request.get("claims", {}).get("receipt_digest") != p4_receipt["receipt_digest"]
            or request.get("claims", {}).get("artifact_digest") != p.digest(body.get("fixture_observation"))):
        _fail("QLI_PRODUCER_REVIEW_BINDING_INVALID")
    import qualification_trust_capsule as qtc
    qtc.verify_reviewer_attestation_record(
        policy, run_id, case, request.get("claims", {}).get("reviewer_attestation"))
    verify_response(raw_response, request=request, policy=policy, policy_digest=policy_digest)
    if raw_response.get("receipt", {}).get("binding_digest") != p.digest(review_binding):
        _fail("QLI_PRODUCER_REVIEW_SIGNATURE_BINDING_INVALID")
    return {**value, "resource_reservation": {
        "case_id": case,
        "scope_identity": body["evidence_payload"]["resources"]["scope_identity"],
        "observation_digest": p.digest(body["evidence_payload"]["resources"]),
        "observation": body["evidence_payload"]["resources"],
    }}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("serve",))
    parser.add_argument("--socket", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        from dev_storage_r01_live_policy import load, require_complete_qli_policy
        policy, policy_digest = load()
        require_complete_qli_policy(policy)
        serve(policy, policy_digest, socket_path=args.socket)
        return 0
    except (ReviewError, OSError, TypeError, ValueError, KeyError) as exc:
        print(p.canonical({"status": "blocked", "reason_code": str(exc) or "QLI_PRODUCER_REVIEWER_BLOCKED",
                           "production_access": False, "sanitized": True}).decode())
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
