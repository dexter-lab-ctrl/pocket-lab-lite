from pathlib import Path
import shutil
import sys
import tempfile
import os
import socket

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

import dev_storage_c3_authority as authority
import dev_storage_c3_admin as admin
import dev_storage_policy as p
import dev_storage_c3_reviewer as reviewer


SOURCE = "a" * 40
TREE = "b" * 40
HANDOFF = "c" * 64
RUN = "d" * 32
WORKSPACE = "e" * 64
EXECUTOR = "f" * 64


def _public(key):
    return key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()


def _trust_keys():
    return Ed25519PrivateKey.generate(), Ed25519PrivateKey.generate()


def _trust_body(service, administrator):
    service_public = _public(service)
    administrator_public = _public(administrator)
    records = {
        name: {"observed": True, "result": "passed", "digest": "1" * 64}
        for name in (
            "read", "prepare", "commit", "reconcile", "unavailable_readback",
            "conflicting_readback", "cross_uid_authentication", "socket_ownership",
            "old_response_rejection", "exact_retry_after_response_loss",
            "authority_restart", "no_secret_logging",
        )
    }
    body = {
        "schema_version": "pocketlab-lite.p4-c3-trust-transport/v1",
        "evidence_id": "0" * 64,
        "source_head": SOURCE, "source_tree": TREE,
        "handoff_manifest_digest": HANDOFF, "qualification_run_id": RUN,
        "workspace_identity": WORKSPACE, "executor_id": EXECUTOR,
        "service_public_key": service_public,
        "service_key_id": authority._key_id(service_public),
        "administrator_public_key": administrator_public,
        "administrator_key_id": authority._key_id(administrator_public),
        "service_uid": 2001, "client_uid": 1000, "administrator_uid": 2001,
        "same_uid": False, "administrative_independence_attested": True,
        "private_state_outside_repository": True, "development_key_bytes": 32,
        "operational_key": False, "private_key_retained_outside_evidence": True,
        "socket": {"owner_uid": 2001, "mode": 0o660,
                   "owner_verified": True, "permissions_verified": True,
                   "private": True, "path_digest": "2" * 64},
        "exchange_records": records, "development_only": True,
        "execution_authorization": False, "operational_activation": False,
        "created_at": "2026-12-11T00:00:00Z",
    }
    body["evidence_id"] = authority._body_id(body, "evidence_id")
    value = {"schema_version": body["schema_version"], "body": body,
             "service_signature": service.sign(p.canonical(body)).hex(),
             "administrator_signature": administrator.sign(p.canonical(body)).hex()}
    return value


def _matrix(service, administrator, trust_digest):
    migration_digest, intent_digest, rotation_digest = "3" * 64, "4" * 64, "5" * 64
    expected = {
        "source_head": SOURCE, "source_tree": TREE,
        "handoff_manifest_digest": HANDOFF, "qualification_run_id": RUN,
        "workspace_identity": WORKSPACE, "executor_id": EXECUTOR,
        "trust_transport_digest": trust_digest,
        "migration_review_digest": migration_digest,
        "intent_digest": intent_digest,
        "rotation_review_digest": rotation_digest,
    }
    boundaries = []
    for index, boundary_id in enumerate(authority.BOUNDARY_IDS):
        boundaries.append({
            "boundary_id": boundary_id, "result": "passed",
            "interruption_location": "test-seam-" + str(index),
            "local_durable_state_digest": "6" * 64,
            "external_durable_state_digest": "7" * 64,
            "restart_result": "restarted",
            "reconciliation_result": "reconciled",
            "retry_result": "exact",
            "terminal_evidence_digest": "8" * 64,
            "cleanup_result": "complete", "unresolved_state": False,
            **expected,
        })
    body = {
        "schema_version": "pocketlab-lite.p4-c3-ten-boundary-matrix/v1",
        "matrix_id": "0" * 64, **expected,
        "durable_intent_reopen_verified": True, "boundaries": boundaries,
        "development_only": True, "execution_authorization": False,
        "operational_activation": False, "created_at": "2026-12-11T00:00:00Z",
    }
    body["matrix_id"] = authority._body_id(body, "matrix_id")
    service_public = _public(service)
    administrator_public = _public(administrator)
    return {
        "schema_version": body["schema_version"], "body": body,
        "service_signature": service.sign(p.canonical(body)).hex(),
        "administrator_signature": administrator.sign(p.canonical(body)).hex(),
    }


def test_trust_transport_requires_dual_signature_and_distinct_uids():
    service, administrator = _trust_keys()
    value = _trust_body(service, administrator)
    verified = authority._verify_trust(
        value, source_head=SOURCE, source_tree=TREE,
        handoff_manifest_digest=HANDOFF, qualification_run_id=RUN,
        workspace_identity=WORKSPACE, executor_id=EXECUTOR,
        service_public_key=_public(service), administrator_public_key=_public(administrator),
    )
    assert verified["digest"] == p.digest(value)
    mutated = {**value, "body": {**value["body"], "client_uid": 2001}}
    with pytest.raises(p.PolicyError, match="SIGNATURE_INVALID"):
        authority._verify_trust(
            mutated, source_head=SOURCE, source_tree=TREE,
            handoff_manifest_digest=HANDOFF, qualification_run_id=RUN,
            workspace_identity=WORKSPACE, executor_id=EXECUTOR,
            service_public_key=_public(service), administrator_public_key=_public(administrator),
        )


def test_matrix_requires_exact_ten_ordered_boundaries():
    service, administrator = _trust_keys()
    trust = _trust_body(service, administrator)
    value = _matrix(service, administrator, p.digest(trust))
    verified = authority._verify_matrix(
        value, source_head=SOURCE, source_tree=TREE,
        handoff_manifest_digest=HANDOFF, qualification_run_id=RUN,
        workspace_identity=WORKSPACE, executor_id=EXECUTOR,
        trust_digest=p.digest(trust), migration_review_digest="3" * 64,
        intent_digest="4" * 64, rotation_review_digest="5" * 64,
        service_public_key=_public(service), administrator_public_key=_public(administrator),
    )
    assert verified["digest"] == p.digest(value)
    body = {**value["body"], "boundaries": list(reversed(value["body"]["boundaries"]))}
    body["matrix_id"] = authority._body_id(body, "matrix_id")
    mutated = {**value, "body": body,
               "service_signature": service.sign(p.canonical(body)).hex(),
               "administrator_signature": administrator.sign(p.canonical(body)).hex()}
    with pytest.raises(p.PolicyError, match="BOUNDARY_SET"):
        authority._verify_matrix(
            mutated, source_head=SOURCE, source_tree=TREE,
            handoff_manifest_digest=HANDOFF, qualification_run_id=RUN,
            workspace_identity=WORKSPACE, executor_id=EXECUTOR,
            trust_digest=p.digest(trust), migration_review_digest="3" * 64,
            intent_digest="4" * 64, rotation_review_digest="5" * 64,
            service_public_key=_public(service), administrator_public_key=_public(administrator),
        )


def test_rotation_is_bound_to_migration_checkpoint_and_current_authority():
    import hashlib

    service = Ed25519PrivateKey.generate()
    old = Ed25519PrivateKey.generate()
    new = Ed25519PrivateKey.generate()
    old_public = _public(old)
    new_public = _public(new)
    old_key_id = hashlib.sha256(bytes.fromhex(old_public)).hexdigest()
    new_key_id = hashlib.sha256(bytes.fromhex(new_public)).hexdigest()
    state = {"workspace": WORKSPACE, "trust": {"generation": 1, "head": "1" * 64},
             "scopes": {}}
    history = {
        "schema_version": "pocketlab-lite.p4-migration-history/v1",
        "workspace": WORKSPACE, "initial_trust_digest": "1" * 64,
        "initial_key_id": old_key_id, "rotations": [], "scopes": [],
    }
    migration_body = {
        "schema_version": "pocketlab-lite.p4-anchor-migration-review/v2",
        "workspace": WORKSPACE, "state_digest": p.digest(state),
        "history_digest": p.digest(history), "source_head": SOURCE,
        "source_tree": TREE, "reviewed_at": "2026-12-11T00:00:00Z",
        "state": state, "history": history,
    }
    migration = {"body": migration_body,
                 "signature": service.sign(p.canonical(migration_body)).hex()}
    rotation_item = {
        "schema_version": "pocketlab-lite.p4-qualifier-rotation/v1",
        "workspace": WORKSPACE, "sequence": 1, "previous": "1" * 64,
        "old_key_id": old_key_id, "new_key_id": new_key_id,
        "new_key": new_public, "at": "2026-12-11T00:00:00Z",
    }
    event = {"body": rotation_item,
             "old_signature": old.sign(p.canonical(rotation_item)).hex(),
             "new_signature": new.sign(p.canonical(rotation_item)).hex()}
    rotation_body = {
        "schema_version": "pocketlab-lite.p4-anchor-rotation-review/v1",
        "workspace": WORKSPACE, "previous_checkpoint": p.digest(state),
        "old_public_key": old_public, "event": event,
        "reviewed_at": "2026-12-11T00:00:00Z",
    }
    rotation = {"body": rotation_body,
                "signature": service.sign(p.canonical(rotation_body)).hex()}
    verified = authority._verify_rotation_review(
        rotation, workspace_identity=WORKSPACE, service_public_key=_public(service),
        migration_review=migration)
    assert verified["digest"] == p.digest(rotation)

    wrong_old = Ed25519PrivateKey.generate()
    wrong_body = {**rotation_body, "old_public_key": _public(wrong_old)}
    wrong = {"body": wrong_body,
             "signature": service.sign(p.canonical(wrong_body)).hex()}
    with pytest.raises(p.PolicyError, match="OLD_AUTHORITY_INVALID"):
        authority._verify_rotation_review(
            wrong, workspace_identity=WORKSPACE, service_public_key=_public(service),
            migration_review=migration)


def test_reviewer_signature_must_be_a_distinct_uid_and_key():
    service, administrator, reviewer = (_ for _ in (Ed25519PrivateKey.generate(),
                                                     Ed25519PrivateKey.generate(),
                                                     Ed25519PrivateKey.generate()))
    service_public, administrator_public, reviewer_public = map(
        _public, (service, administrator, reviewer))
    trust = _trust_body(service, administrator)
    trust_context = authority._verify_trust(
        trust, source_head=SOURCE, source_tree=TREE,
        handoff_manifest_digest=HANDOFF, qualification_run_id=RUN,
        workspace_identity=WORKSPACE, executor_id=EXECUTOR,
        service_public_key=service_public, administrator_public_key=administrator_public,
    )
    body = {
        "schema_version": "pocketlab-lite.p4-c3-independent-review/v1",
        "review_id": "0" * 64, "reviewer_public_key": reviewer_public,
        "reviewer_key_id": authority._key_id(reviewer_public),
        "source_head": SOURCE, "source_tree": TREE,
        "handoff_manifest_digest": HANDOFF,
        "trust_transport_digest": trust_context["digest"],
        "ten_boundary_matrix_digest": "9" * 64,
        "reconciliation_digest": "a" * 64,
        "migration_review_digest": "b" * 64,
        "intent_digest": "c" * 64, "rotation_review_digest": "d" * 64,
        "qualification_run_id": RUN, "workspace_identity": WORKSPACE,
        "executor_id": EXECUTOR, "reviewer_uid": 3000, "authority_uid": 1000,
        "service_uid": 2001, "client_uid": 1000,
        "decision": "approved", "reviewer_independent": True,
        "unresolved_issues": [], "cleanup_verified": True,
        "reviewed_at": "2026-12-11T00:00:00Z",
    }
    body["review_id"] = authority._body_id(body, "review_id")
    value = {"schema_version": body["schema_version"], "body": body,
             "signature": reviewer.sign(p.canonical(body)).hex()}
    result = authority._verify_independent_review(
        value, reviewer_public_key=reviewer_public, source_head=SOURCE,
        source_tree=TREE, handoff_manifest_digest=HANDOFF,
        qualification_run_id=RUN, workspace_identity=WORKSPACE,
        executor_id=EXECUTOR, trust_digest=trust_context["digest"],
        matrix_digest="9" * 64, reconciliation_digest="a" * 64,
        migration_review_digest="b" * 64, intent_digest="c" * 64,
        rotation_review_digest="d" * 64,
        excluded_key_ids={trust_context["service_key_id"], trust_context["administrator_key_id"], EXECUTOR},
        service_uid=2001, client_uid=1000,
    )
    assert result["digest"] == p.digest(value)
    with pytest.raises(p.PolicyError, match="INDEPENDENCE_INVALID"):
        authority._verify_independent_review(
            value, reviewer_public_key=reviewer_public, source_head=SOURCE,
            source_tree=TREE, handoff_manifest_digest=HANDOFF,
            qualification_run_id=RUN, workspace_identity=WORKSPACE,
            executor_id=EXECUTOR, trust_digest=trust_context["digest"],
            matrix_digest="9" * 64, reconciliation_digest="a" * 64,
            migration_review_digest="b" * 64, intent_digest="c" * 64,
            rotation_review_digest="d" * 64,
            excluded_key_ids={trust_context["service_key_id"], trust_context["administrator_key_id"], EXECUTOR},
            service_uid=2001, client_uid=3000,
        )


def test_authority_package_rejects_extra_members(tmp_path):
    root = Path(tempfile.mkdtemp(prefix="p4-c3-authority-test-", dir="/tmp"))
    try:
        for name in authority.PRE_REVIEW_FILES:
            (root / name).write_bytes(b"{}")
        (root / "unexpected.log").write_bytes(b"no raw logs")
        with pytest.raises(p.PolicyError, match="PACKAGE_SET"):
            authority._read_package(root, include_review=False)
    finally:
        shutil.rmtree(root)


def test_programmable_reviewer_rechecks_and_signs_without_activation(monkeypatch):
    reviewer_key = Ed25519PrivateKey.generate()
    trust_key = Ed25519PrivateKey.generate()
    admin_key = Ed25519PrivateKey.generate()
    reviewer_uid = os.geteuid()
    authority_uid = reviewer_uid + 1
    service_uid = reviewer_uid + 2
    client_uid = reviewer_uid + 3
    context = {
        "trust": {"digest": "1" * 64, "service_key_id": authority._key_id(_public(trust_key)),
                  "administrator_key_id": authority._key_id(_public(admin_key)),
                  "body": {"service_uid": service_uid, "client_uid": client_uid}},
        "matrix": {"digest": "2" * 64},
        "reconciliation": {"digest": "3" * 64},
        "migration": {"digest": "4" * 64},
        "intent": {"digest": "5" * 64},
        "rotation": {"digest": "6" * 64},
    }
    monkeypatch.setattr(reviewer.authority, "verify_pre_review", lambda *args, **kwargs: context)
    key_root = Path(tempfile.mkdtemp(prefix="p4-c3-reviewer-key-", dir="/tmp"))
    output_root = Path(tempfile.mkdtemp(prefix="p4-c3-reviewer-out-", dir="/tmp"))
    key_path = key_root / "reviewer.key"
    output_path = output_root / authority.REVIEW_NAME
    try:
        from cryptography.hazmat.primitives.serialization import NoEncryption, PrivateFormat
        key_path.write_bytes(reviewer_key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        key_path.chmod(0o600)
        result = reviewer.review_current_source(
            Path("/tmp/handoff"), Path("/tmp/evidence"), output_path, key_path,
            reviewer_uid=reviewer_uid, authority_uid=authority_uid,
            manifest_digest=HANDOFF, manifest_file_sha256="7" * 64,
            handoff_source_head=SOURCE, handoff_source_tree=TREE,
            handoff_qualification_run_id=RUN,
            handoff_workspace_identity=WORKSPACE, handoff_executor_id=EXECUTOR,
            source_head=SOURCE, source_tree=TREE, qualification_run_id=RUN,
            workspace_identity=WORKSPACE, executor_id=EXECUTOR,
            service_public_key=_public(trust_key),
            administrator_public_key=_public(admin_key),
        )
        assert result["execution_authorization"] is False
        signed = p.load_json(output_path)
        p.validate_schema("p4-c3-independent-review", signed)
        assert signed["body"]["reviewer_uid"] == reviewer_uid
        assert signed["body"]["service_uid"] == service_uid
    finally:
        shutil.rmtree(key_root)
        shutil.rmtree(output_root)


def test_external_admin_rejects_same_uid_without_provisioning(tmp_path):
    key = Ed25519PrivateKey.generate()
    key_path = tmp_path / "administrator.key"
    from cryptography.hazmat.primitives.serialization import NoEncryption, PrivateFormat
    key_path.write_bytes(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
    key_path.chmod(0o600)
    with pytest.raises(p.PolicyError, match="UIDS_NOT_DISTINCT"):
        admin.provision(
            tmp_path / "admin-root", workspace=WORKSPACE,
            service_uid=os.geteuid(), client_uid=os.geteuid(),
            administrator_key_file=key_path,
        )


def test_external_admin_signs_only_complete_sanitized_observations(tmp_path):
    service = Ed25519PrivateKey.generate()
    administrator = Ed25519PrivateKey.generate()
    from cryptography.hazmat.primitives.serialization import NoEncryption, PrivateFormat

    base = Path(tempfile.mkdtemp(prefix="p4-c3-admin-test-", dir="/tmp"))
    try:
        root = base / "admin-root"
        root.mkdir(mode=0o700)
        key_dir = root / "keys"
        key_dir.mkdir(mode=0o700)
        service_key_path = key_dir / "service.key"
        administrator_key_path = base / "administrator.key"
        service_key_path.write_bytes(service.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        administrator_key_path.write_bytes(administrator.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        service_key_path.chmod(0o600)
        administrator_key_path.chmod(0o600)
        service_public = _public(service)
        administrator_public = _public(administrator)
        transport = base / "transport"
        transport.mkdir(mode=0o750)
        socket_path = transport / "anchor.sock"
        listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        listener.bind(str(socket_path))
        listener.close()
        socket_path.chmod(0o660)
        config = {
        "schema_version": admin.CONFIG_VERSION,
        "workspace": WORKSPACE,
        "service_uid": os.geteuid(),
        "client_uid": 65534,
        "administrator_uid": os.geteuid(),
        "service_gid": os.getegid(),
        "service_public_key": service_public,
        "service_key_id": authority._key_id(service_public),
        "administrator_public_key": administrator_public,
        "administrator_key_id": authority._key_id(administrator_public),
        "state_dir": "state", "key_dir": "keys",
        "socket_path": str(socket_path),
        "socket_path_digest": __import__("hashlib").sha256(os.fsencode(socket_path)).hexdigest(),
        "development_only": True, "operational_key": False,
        "execution_authorization": False, "operational_activation": False,
        "created_at": "2026-12-11T00:00:00Z",
        }
        config["root_digest"] = p.digest({
        "workspace": config["workspace"], "service_uid": config["service_uid"],
        "client_uid": config["client_uid"], "service_key_id": config["service_key_id"],
        "administrator_key_id": config["administrator_key_id"],
        "socket_path_digest": config["socket_path_digest"],
        })
        (root / "provisioning.json").write_bytes(p.canonical(config))
        (root / "provisioning.json").chmod(0o640)
        observations = {
        "schema_version": admin.OBSERVATION_VERSION,
        "workspace": WORKSPACE,
        "service_uid": os.geteuid(), "client_uid": 65534,
        "socket": admin._socket_proof(root, config),
        "records": {
            name: {"observed": True, "result": "passed", "digest": f"{index + 1:064x}"}
            for index, name in enumerate(admin.EXCHANGE_NAMES)
        },
        }
        observation_path = base / admin.OBSERVATION_NAME
        observation_path.write_bytes(p.canonical(observations))
        evidence_dir = base / "evidence"
        evidence_dir.mkdir(mode=0o700)
        output = evidence_dir / authority.TRUST_NAME
        result = admin.sign_exchange_evidence(
        root, observation_path, output,
        source_head=SOURCE, source_tree=TREE,
        handoff_manifest_digest=HANDOFF, qualification_run_id=RUN,
        workspace_identity=WORKSPACE, executor_id=EXECUTOR,
        service_key_file=service_key_path,
        administrator_key_file=administrator_key_path,
        )
        assert result["status"] == "C3_TRUST_TRANSPORT_SIGNED"
        signed = p.load_json(output)
        verified = authority._verify_trust(
        signed, source_head=SOURCE, source_tree=TREE,
        handoff_manifest_digest=HANDOFF, qualification_run_id=RUN,
        workspace_identity=WORKSPACE, executor_id=EXECUTOR,
        service_public_key=service_public,
        administrator_public_key=administrator_public,
        )
        assert verified["body"]["development_only"] is True
        assert len(verified["body"]["exchange_records"]) == 12
    finally:
        shutil.rmtree(base)


def test_pre_review_returns_context_for_reviewer_and_final_authority(monkeypatch):
    admission = {"receipt_count": 22, "released_reservation_count": 22,
                 "current_source_handoff_verified": True,
                 "review_records_verified": True, "journal_verified": True,
                 "recovery_lineage_verified": True}
    trust = {"digest": "1" * 64, "service_key_id": "2" * 64,
             "administrator_key_id": "3" * 64, "body": {}}
    values = {
        "migration": {"digest": "4" * 64, "body": {}},
        "intent": {"digest": "5" * 64, "body": {}},
        "rotation": {"digest": "6" * 64, "body": {}},
        "matrix": {"digest": "7" * 64, "body": {}},
        "reconciliation": {"digest": "8" * 64, "body": {}},
    }
    monkeypatch.setattr(authority.handoff, "admit_current_source", lambda *args, **kwargs: admission)
    monkeypatch.setattr(authority, "_read_package", lambda *args, **kwargs: Path("/tmp"))
    monkeypatch.setattr(authority, "_member", lambda *args, **kwargs: {})
    monkeypatch.setattr(authority, "_verify_trust", lambda *args, **kwargs: trust)
    monkeypatch.setattr(authority, "_verify_migration_review", lambda *args, **kwargs: values["migration"])
    monkeypatch.setattr(authority, "_verify_intent", lambda *args, **kwargs: values["intent"])
    monkeypatch.setattr(authority, "_verify_rotation_review", lambda *args, **kwargs: values["rotation"])
    monkeypatch.setattr(authority, "_verify_matrix", lambda *args, **kwargs: values["matrix"])
    monkeypatch.setattr(authority, "_verify_reconciliation", lambda *args, **kwargs: values["reconciliation"])
    context = authority.verify_pre_review(
        Path("/tmp/handoff"), Path("/tmp/evidence"),
        manifest_digest=HANDOFF, manifest_file_sha256="7" * 64,
        handoff_source_head=SOURCE, handoff_source_tree=TREE,
        handoff_qualification_run_id=RUN,
        handoff_workspace_identity=WORKSPACE, handoff_executor_id=EXECUTOR,
        source_head=SOURCE, source_tree=TREE, qualification_run_id=RUN,
        workspace_identity=WORKSPACE, executor_id=EXECUTOR,
        service_public_key="a" * 64, administrator_public_key="b" * 64,
    )
    assert context["admission"] is admission
    assert context["trust"] is trust
    assert context["matrix"] is values["matrix"]


@pytest.mark.parametrize("name", [
    "p4-c3-trust-transport", "p4-c3-ten-boundary-matrix",
    "p4-c3-independent-review", "p4-c3-reconciliation",
    "p4-c3-authority-report",
])
def test_new_authority_schemas_are_valid(name):
    from jsonschema import Draft202012Validator
    Draft202012Validator.check_schema(p.load_json(ROOT / "contracts/dev-storage" / (name + ".schema.json")))
