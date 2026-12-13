"""Focused C2 transport, journal and authority-service regressions."""
from pathlib import Path
import hashlib
import os
import sys
import threading

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_accounting_journal as journal
import dev_storage_accounting_enforcement as enforcement
import dev_storage_accounting_service as service
import dev_storage_accounting_transport as transport
import dev_storage_policy as p


def _keys():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    authority_key = Ed25519PrivateKey.generate()
    executor_key = Ed25519PrivateKey.generate()
    authority_public = authority_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    executor_public = executor_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    authority = {
        "authority_id": "c2-disposable-service",
        "authority_type": "service_resource",
        "key_id": hashlib.sha256(authority_public).hexdigest(),
        "public_key": authority_public.hex(),
        "boundary_identity": "a" * 64,
    }
    executor = {"key_id": hashlib.sha256(executor_public).hexdigest(),
                "public_key": executor_public.hex()}
    return authority_key, executor_key, authority, executor


def test_journal_reopens_and_rejects_conflicting_request(tmp_path):
    os.chmod(tmp_path, 0o700)
    path = tmp_path / "authority.sqlite"
    body = {"protocol_version": transport.PROTOCOL_VERSION, "request_id": "a" * 64,
            "nonce": "b" * 64, "executor_id": "c" * 64, "command": "status",
            "payload": {}}
    response = {"ok": True, "result": {}, "error": None}
    with journal.Journal(path, authority_id="c2-journal", authority_type="service_resource",
                         key_id="d" * 64) as store:
        store.record_request(body["request_id"], body["nonce"], body, response)
        assert store.lookup_request(body["request_id"], body["nonce"], body) == response
        with pytest.raises(p.PolicyError, match="REQUEST_CONFLICT"):
            store.lookup_request(body["request_id"], body["nonce"], {**body, "command": "capabilities"})
        tx = "e" * 64
        store.reserve(transaction_id=tx, binding={"workspace": "f" * 64},
                      reservation={"initial_bytes": 0},
                      generation_reservation_id="1" * 32,
                      expires_at="2099-01-01T00:00:00Z")
        store.append_message(tx, phase="begin", body={"phase": "begin"},
                             state="begun", previous_digest=None)
        store.transition(tx, "executing")
        assert store.integrity()["integrity"] == "ok"
    with journal.Journal(path, authority_id="c2-journal", authority_type="service_resource",
                         key_id="d" * 64) as reopened:
        assert reopened.get(tx)["state"] == "executing"
        assert len(reopened.messages(tx)) == 1


def test_authenticated_transport_is_idempotent_and_does_not_reexecute(tmp_path):
    os.chmod(tmp_path, 0o700)
    authority_key, executor_key, authority, executor = _keys()
    endpoint = tmp_path / "authority.sock"
    path = tmp_path / "journal.sqlite"
    store = journal.Journal(path, authority_id=authority["authority_id"],
                            authority_type=authority["authority_type"], key_id=authority["key_id"])
    calls = []
    server = transport.AuthorityServer(
        endpoint=endpoint, authority=authority, executor=executor,
        private_key=authority_key, journal=store,
        handler=lambda request: calls.append(request["payload"]) or {"accepted": True})
    client = transport.AuthorityClient(endpoint=endpoint, authority=authority,
                                       executor_id=executor["key_id"],
                                       private_key=executor_key, timeout=2)
    request_id, nonce = "2" * 64, "3" * 64

    def one_request():
        server.serve_once(timeout=2)

    server.bind()
    try:
        thread = threading.Thread(target=one_request)
        thread.start()
        assert client.request("echo", {"case": "fixture"}, request_id=request_id,
                              nonce=nonce, retries=0) == {"accepted": True}
        thread.join(2)
        assert not thread.is_alive()
        thread = threading.Thread(target=one_request)
        thread.start()
        assert client.request("echo", {"case": "fixture"}, request_id=request_id,
                              nonce=nonce, retries=0) == {"accepted": True}
        thread.join(2)
        assert not thread.is_alive()
        assert calls == [{"case": "fixture"}]
    finally:
        server.close()
        store.close()


def test_transport_rejects_wrong_executor_signature(tmp_path):
    os.chmod(tmp_path, 0o700)
    authority_key, executor_key, authority, executor = _keys()
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    wrong_key = Ed25519PrivateKey.generate()
    store = journal.Journal(tmp_path / "journal.sqlite",
                            authority_id=authority["authority_id"],
                            authority_type=authority["authority_type"], key_id=authority["key_id"])
    server = transport.AuthorityServer(
        endpoint=tmp_path / "wrong.sock", authority=authority, executor=executor,
        private_key=authority_key, journal=store, handler=lambda request: {})
    client = transport.AuthorityClient(endpoint=tmp_path / "wrong.sock", authority=authority,
                                       executor_id=executor["key_id"], private_key=wrong_key,
                                       timeout=1)
    server.bind()
    thread = threading.Thread(target=lambda: server.serve_once(timeout=1))
    thread.start()
    with pytest.raises(p.PolicyError, match="TRANSPORT_"):
        client.request("echo", {}, retries=0)
    thread.join(2)
    server.close()
    store.close()


def test_authority_engine_owns_journal_and_rejects_unenforced_physical_boundary(tmp_path):
    os.chmod(tmp_path, 0o700)
    authority_key, _, authority, executor = _keys()
    from cryptography.hazmat.primitives.serialization import (Encoding, NoEncryption,
                                                               PrivateFormat, PublicFormat)

    public = authority_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    private_path = tmp_path / "authority.key"
    private_path.write_bytes(authority_key.private_bytes(
        Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
    os.chmod(private_path, 0o600)
    authority = {**authority, "authority_id": "c2-disposable-physical",
                 "authority_type": "physical_backing",
                 "key_id": hashlib.sha256(public).hexdigest(),
                 "public_key": public.hex(), "boundary_identity": "a" * 64}
    discovery = enforcement.capability_discovery(tmp_path)
    boundary = {
        "path": str(tmp_path), "mechanism": "project_quota", "kernel_enforced": True,
        "filesystem_identity": discovery["filesystem"]["device_identity"],
        "boundary_identity": "a" * 64,
        "storage_identity": "b" * 64, "mount_identity": "c" * 64,
        "source_identity": "d" * 64, "destination_identity": "e" * 64,
        "workspace": "f" * 64, "filesystem_type": "ext4",
        "authority_mode": "dedicated", "semantics": "exclusive_physical_categories/v1",
    }
    engine = service.AuthorityEngine({
        "authority": authority,
        "executor": {"executor_id": executor["key_id"], "public_key": executor["public_key"]},
        "boundary": boundary,
        "reservation": {"initial_bytes": 0, "capacity_bytes": 10**9,
                         "reserved_incremental_bytes": 1, "minimum_free_bytes": 0,
                         "minimum_free_inodes": 0},
        "journal_path": str(tmp_path / "journal.sqlite"),
        "private_key_path": str(private_path), "endpoint": str(tmp_path / "authority.sock"),
        "development_only": True})
    try:
        assert engine.handle({"command": "capabilities", "payload": {}})[
            "execution_authorization"] is False
        binding = {"case_id": "Q9-001", "qualification_run_id": "1" * 32,
                   "executor_id": executor["key_id"], "source_head": "2" * 40,
                   "source_tree": "3" * 40, "producer_id": "producer",
                   "artifact_class": "artifact", "profile_id": "profile",
                   "operation": "recover", "workspace": "f" * 64,
                   "contract_digest": "4" * 64, "resource_scope_identity": "5" * 64,
                   "producer_run_id": "6" * 32, "artifact_generation": "7" * 32}
        limits = {name: 1 for name in service.LIMITS}
        with pytest.raises(p.PolicyError, match="PHYSICAL_QUOTA_UNAVAILABLE"):
            engine.handle({"command": "reserve", "payload": {
                "transaction_id": "8" * 64, "binding": binding,
                "boundary": {key: boundary[key] for key in service.BOUNDARY_FIELDS},
                "limits": limits, "reservation": engine.reservation,
                "generation_reservation_id": "9" * 32,
                "expires_at": "2099-01-01T00:00:00Z"}})
    finally:
        engine.close()


def test_authority_engine_replays_generation_with_qualification_context(monkeypatch, tmp_path):
    os.chmod(tmp_path, 0o700)
    authority_key, _, authority, executor = _keys()
    from cryptography.hazmat.primitives.serialization import (Encoding, NoEncryption,
                                                               PrivateFormat, PublicFormat)

    public = authority_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    private_path = tmp_path / "authority.key"
    private_path.write_bytes(authority_key.private_bytes(
        Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
    os.chmod(private_path, 0o600)
    authority = {**authority, "authority_id": "c2-generation-physical",
                 "authority_type": "physical_backing",
                 "key_id": hashlib.sha256(public).hexdigest(),
                 "public_key": public.hex(), "boundary_identity": "a" * 64}

    class FakePhysicalAdapter:
        supported = True

        def __init__(self, boundary):
            self.boundary = boundary

        def capabilities(self):
            return {"supported": True, "enforcement": "fixture",
                    "guarantees": ["allocation_time"], "unsupported": []}

        def reserve(self, limits):
            return {"status": "reserved", "reservation_digest": p.digest(limits)}

    monkeypatch.setattr(service, "PhysicalQuotaAdapter", FakePhysicalAdapter)
    boundary = {
        "path": str(tmp_path), "mechanism": "project_quota", "kernel_enforced": True,
        "filesystem_identity": "d" * 64, "boundary_identity": "a" * 64,
        "storage_identity": "b" * 64, "mount_identity": "c" * 64,
        "source_identity": "e" * 64, "destination_identity": "f" * 64,
        "workspace": "1" * 64, "filesystem_type": "ext4",
        "authority_mode": "dedicated", "semantics": "exclusive_physical_categories/v1",
    }
    engine = service.AuthorityEngine({
        "authority": authority,
        "executor": {"executor_id": executor["key_id"], "public_key": executor["public_key"]},
        "boundary": boundary,
        "reservation": {"initial_bytes": 0, "capacity_bytes": 10**9,
                         "reserved_incremental_bytes": 1, "minimum_free_bytes": 0,
                         "minimum_free_inodes": 0},
        "journal_path": str(tmp_path / "journal.sqlite"),
        "private_key_path": str(private_path), "endpoint": str(tmp_path / "authority.sock"),
        "development_only": True})
    limits = {name: 1 for name in service.LIMITS}
    base = {"case_id": "Q9-001", "qualification_run_id": "1" * 32,
            "executor_id": executor["key_id"], "source_head": "2" * 40,
            "source_tree": "3" * 40, "producer_id": "producer",
            "artifact_class": "artifact", "profile_id": "profile",
            "operation": "recover", "workspace": "1" * 64,
            "contract_digest": "4" * 64, "resource_scope_identity": "5" * 64,
            "producer_run_id": "6" * 32, "artifact_generation": "7" * 32}
    common = {"transaction_id": "8" * 64, "binding": base,
              "boundary": {key: boundary[key] for key in service.BOUNDARY_FIELDS},
              "limits": limits, "reservation": engine.reservation,
              "generation_reservation_id": "9" * 32,
              "expires_at": "2099-01-01T00:00:00Z"}
    try:
        engine.handle({"command": "reserve", "payload": common})
        engine.handle({"command": "begin", "payload": common})
        generation = {**base, "qualification_context_digest": "a" * 64}
        first = engine.handle({"command": "generation-finalize", "payload": {
            "transaction_id": common["transaction_id"],
            "generation_reservation_id": common["generation_reservation_id"],
            "binding": generation}})["generation"]
        replay = engine.handle({"command": "generation-finalize", "payload": {
            "transaction_id": common["transaction_id"],
            "generation_reservation_id": common["generation_reservation_id"],
            "binding": generation}})["generation"]
        assert first == replay
        assert first["body"]["binding"] == generation
    finally:
        engine.close()
