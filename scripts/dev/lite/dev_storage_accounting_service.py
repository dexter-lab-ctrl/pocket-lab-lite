"""Development/qualification accounting authority service.

The service owns the private authority key and durable journal.  The case
executor talks to it only through the authenticated Unix transport.  Physical
allocation admission is delegated to the reviewed quota adapter and therefore
fails closed on an ordinary directory.  Service admission can use an already
delegated cgroup-v2 boundary.  This module never creates an operational trust
root and is not a production daemon.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import argparse
import hashlib
import os
from pathlib import Path
import re

import dev_storage_policy as p
from dev_storage_accounting_enforcement import CgroupV2Adapter, PhysicalQuotaAdapter
from dev_storage_accounting_journal import Journal, JournalError
from dev_storage_accounting_transport import AuthorityServer, TransportError


TRANSACTION_VERSION = "pocketlab-lite.p4-accounting-transaction/v1"
GENERATION_VERSION = "pocketlab-lite.p4-generation-reservation/v1"
HEX64 = re.compile(r"^[a-f0-9]{64}$")
HEX32 = re.compile(r"^[a-f0-9]{32}$")
LIMITS = ("aggregate_storage_bytes", "temporary_storage_bytes",
          "staging_storage_bytes", "archive_restore_storage_bytes",
          "free_bytes_reserve", "free_inode_reserve", "cpu_usec",
          "memory_bytes", "processes")
BOUNDARY_FIELDS = ("boundary_identity", "storage_identity", "mount_identity",
                   "source_identity", "destination_identity", "workspace",
                   "filesystem_type", "authority_mode", "semantics")


def _fail(reason):
    raise p.PolicyError("P4_ACCOUNTING_SERVICE_" + reason)


def _now():
    return p.utc(datetime.now(timezone.utc).isoformat())


def _load_private(path, authority):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        _fail("PRIVATE_KEY_INVALID")
    if path.stat().st_mode & 0o077:
        _fail("PRIVATE_KEY_NOT_PRIVATE")
    raw = path.read_bytes()
    if len(raw) != 32:
        _fail("PRIVATE_KEY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        key = Ed25519PrivateKey.from_private_bytes(raw)
        public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    except (ImportError, ValueError, TypeError) as exc:
        raise p.PolicyError("P4_ACCOUNTING_SERVICE_KEY_UNAVAILABLE") from exc
    if hashlib.sha256(bytes.fromhex(public)).hexdigest() != authority["key_id"]:
        _fail("PRIVATE_KEY_ID_CHANGED")
    if public != authority["public_key"]:
        _fail("PRIVATE_KEY_PUBLIC_MISMATCH")
    return key


def _sign(key, body):
    try:
        return key.sign(p.canonical(body)).hex()
    except (AttributeError, TypeError, ValueError) as exc:
        raise p.PolicyError("P4_ACCOUNTING_SERVICE_SIGN_FAILED") from exc


def _transaction(body, key):
    schema = ("p4-generation-reservation" if body.get("schema_version") == GENERATION_VERSION
              else "p4-accounting-transaction")
    p.validate_schema(schema, {"body": body, "signature": "0" * 128})
    return {"body": body, "signature": _sign(key, body)}


def _limits(value):
    if not isinstance(value, dict) or set(value) != set(LIMITS):
        _fail("LIMITS_INVALID")
    if any(type(value[key]) is not int or value[key] < 0 for key in LIMITS):
        _fail("LIMITS_INVALID")
    return value


class AuthorityEngine:
    """Authority-owned request dispatcher."""

    def __init__(self, config):
        if not isinstance(config, dict):
            _fail("CONFIG_INVALID")
        self.config = config
        self.authority = config["authority"]
        self.executor = config["executor"]
        self.boundary_config = config["boundary"]
        self.boundary = {key: self.boundary_config[key] for key in BOUNDARY_FIELDS}
        self.reservation = config["reservation"]
        if config.get("development_only") is not True:
            _fail("OPERATIONAL_TRUST_NOT_PROVISIONED")
        from dev_storage_accounting_authority import validate_trust
        validate_trust(self.authority)
        if (self.executor.get("executor_id") in {self.authority["key_id"], self.authority["authority_id"]}
                or not HEX64.fullmatch(self.executor.get("executor_id", ""))):
            _fail("EXECUTOR_NOT_INDEPENDENT")
        self.key = _load_private(config["private_key_path"], self.authority)
        self.journal = Journal(config["journal_path"],
                               authority_id=self.authority["authority_id"],
                               authority_type=self.authority["authority_type"],
                               key_id=self.authority["key_id"])
        if self.authority["authority_type"] == "physical_backing":
            self.adapter = PhysicalQuotaAdapter(self.boundary_config)
        elif self.authority["authority_type"] == "service_resource":
            self.adapter = CgroupV2Adapter(self.boundary_config)
        else:
            _fail("AUTHORITY_TYPE_INVALID")
        if (not isinstance(self.reservation, dict)
                or set(self.reservation) != {"initial_bytes", "capacity_bytes",
                                              "reserved_incremental_bytes", "minimum_free_bytes",
                                              "minimum_free_inodes"}
                or any(type(value) is not int or value < 0 for value in self.reservation.values())):
            _fail("RESERVATION_INVALID")
        self.starts = {}

    def close(self):
        self.journal.close()

    def _check_common(self, payload):
        required = {"transaction_id", "binding", "boundary", "limits",
                    "reservation", "generation_reservation_id", "expires_at"}
        if set(payload) != required:
            _fail("REQUEST_SHAPE_INVALID")
        if not HEX64.fullmatch(payload["transaction_id"] or "") or not HEX32.fullmatch(payload["generation_reservation_id"] or ""):
            _fail("TRANSACTION_ID_INVALID")
        if payload["boundary"] != self.boundary:
            _fail("BOUNDARY_CHANGED")
        _limits(payload["limits"])
        if (not isinstance(payload["binding"], dict)
                or not isinstance(payload["reservation"], dict)
                or payload["reservation"] != self.reservation):
            _fail("BINDING_INVALID")
        if p.instant(payload["expires_at"]) <= p.instant(_now()):
            _fail("RESERVATION_EXPIRED")
        if payload["binding"].get("workspace") != self.boundary.get("workspace"):
            _fail("WORKSPACE_CHANGED")
        p.validate_schema("p4-accounting-transaction", {
            "body": {"schema_version": TRANSACTION_VERSION, "phase": "begin",
                     "sequence": 0, "previous": None, "transaction_id": payload["transaction_id"],
                     "authority_id": self.authority["authority_id"],
                     "authority_type": self.authority["authority_type"],
                     "key_id": self.authority["key_id"], "issued_at": _now(),
                     "expires_at": payload["expires_at"], "binding": payload["binding"],
                     "boundary": payload["boundary"], "limits": payload["limits"],
                     "enforcement": "allocation_time", "measurement": None,
                     "reservation": payload["reservation"],
                     "generation_reservation_id": payload["generation_reservation_id"]},
            "signature": "0" * 128})
        return payload

    def _capabilities(self):
        return {"authority": self.authority, "boundary": {
            key: value for key, value in self.boundary.items()},
            "adapter": self.adapter.capabilities(),
            "trust_policy": self.config.get("trust_policy", {}),
            "development_only": self.config.get("development_only") is True,
            "journal": self.journal.integrity(), "execution_authorization": False}

    def handle(self, request):
        command = request.get("command")
        payload = request.get("payload")
        if not isinstance(payload, dict):
            _fail("PAYLOAD_INVALID")
        if command == "capabilities":
            if payload:
                _fail("CAPABILITY_PAYLOAD_INVALID")
            return self._capabilities()
        if command == "reserve":
            return self.reserve(payload)
        if command == "begin":
            return self.begin(payload)
        if command == "generation-finalize":
            return self.generation_finalize(payload)
        if command == "recover":
            return self.recover(payload)
        if command == "finish-prepare":
            return self.finish_prepare(payload)
        if command == "finish-commit":
            return self.finish_commit(payload)
        if command == "abort":
            return self.abort(payload)
        if command == "status":
            return {"transaction": self.journal.get(payload.get("transaction_id"))}
        _fail("COMMAND_UNSUPPORTED")

    def reserve(self, payload):
        self._check_common(payload)
        existing = None
        try:
            existing = self.journal.get(payload["transaction_id"])
        except JournalError as exc:
            if str(exc) != "P4_ACCOUNTING_JOURNAL_TRANSACTION_MISSING":
                raise
        if (existing is not None and self.authority["authority_type"] == "service_resource"
                and payload["transaction_id"] not in self.starts):
            _fail("SERVICE_BASELINE_UNAVAILABLE")
        if existing is not None:
            # A retried reservation must not re-run admission or reset a
            # service baseline.  The journal performs the exact conflict
            # check and returns the durable state without changing it.
            row = self.journal.reserve(
                transaction_id=payload["transaction_id"], binding=payload["binding"],
                reservation=payload["reservation"],
                generation_reservation_id=payload["generation_reservation_id"],
                expires_at=payload["expires_at"])
            return {"transaction_id": payload["transaction_id"],
                    "generation_reservation_id": payload["generation_reservation_id"],
                    "state": row["state"],
                    "reservation": {"status": "replayed"},
                    "execution_authorization": False}
        if self.authority["authority_type"] == "physical_backing":
            reservation = self.adapter.reserve(payload["limits"])
        else:
            reservation = self.adapter.admit(payload["limits"])
            service_start = self.adapter.begin()
        row = self.journal.reserve(
            transaction_id=payload["transaction_id"], binding=payload["binding"],
                reservation=payload["reservation"],
                generation_reservation_id=payload["generation_reservation_id"],
                expires_at=payload["expires_at"])
        if self.authority["authority_type"] == "service_resource":
            self.starts[payload["transaction_id"]] = service_start
        return {"transaction_id": payload["transaction_id"],
                "generation_reservation_id": payload["generation_reservation_id"],
                "state": row["state"], "reservation": reservation,
                "execution_authorization": False}

    def _row_payload(self, payload):
        self._check_common(payload)
        row = self.journal.get(payload["transaction_id"])
        accepted_binding = row["final_binding"] or row["begin_binding"]
        if (accepted_binding != payload["binding"]
                or row["reservation"] != payload["reservation"]
                or row["generation_reservation_id"] != payload["generation_reservation_id"]):
            _fail("TRANSACTION_BINDING_CHANGED")
        return row

    def begin(self, payload):
        row = self._row_payload(payload)
        if row["state"] == "begun":
            messages = self.journal.messages(payload["transaction_id"])
            return {"transaction": _transaction(messages[0]["body"], self.key),
                    "state": row["state"], "execution_authorization": False}
        if row["state"] != "reserved":
            _fail("BEGIN_STATE_INVALID")
        issued = _now()
        body = {"schema_version": TRANSACTION_VERSION, "phase": "begin", "sequence": 0,
                "previous": None, "transaction_id": payload["transaction_id"],
                "authority_id": self.authority["authority_id"],
                "authority_type": self.authority["authority_type"],
                "key_id": self.authority["key_id"], "issued_at": issued,
                "expires_at": payload["expires_at"], "binding": payload["binding"],
                "boundary": payload["boundary"], "limits": payload["limits"],
                "enforcement": "allocation_time", "measurement": None,
                "reservation": payload["reservation"],
                "generation_reservation_id": payload["generation_reservation_id"]}
        row = self.journal.append_message(payload["transaction_id"], phase="begin",
                                          body=body, state="begun", previous_digest=None)
        return {"transaction": _transaction(body, self.key), "state": row["state"],
                "execution_authorization": False}

    def generation_finalize(self, payload):
        required = {"transaction_id", "generation_reservation_id", "binding"}
        if set(payload) != required or not HEX64.fullmatch(payload["transaction_id"] or ""):
            _fail("GENERATION_REQUEST_INVALID")
        row = self.journal.get(payload["transaction_id"])
        required_binding = {"case_id", "qualification_run_id", "executor_id",
                            "source_head", "source_tree", "producer_id", "artifact_class",
                            "profile_id", "operation", "workspace", "contract_digest",
                            "resource_scope_identity", "producer_run_id", "artifact_generation"}
        if (payload["generation_reservation_id"] != row["generation_reservation_id"]
                or not isinstance(payload["binding"], dict)
                or set(payload["binding"]) not in (
                    required_binding, required_binding | {"qualification_context_digest"})
                or payload["binding"]["workspace"] != self.boundary["workspace"]):
            _fail("GENERATION_BINDING_CHANGED")
        if row["state"] == "executing" and row["final_binding"] == payload["binding"]:
            messages = self.journal.messages(payload["transaction_id"])
            for item in messages:
                if item["phase"] == "generation":
                    return {"generation": _transaction(item["body"], self.key),
                            "state": row["state"], "execution_authorization": False}
        if row["state"] not in {"begun", "executing", "recovering"}:
            _fail("GENERATION_STATE_INVALID")
        body = {"schema_version": GENERATION_VERSION,
                "transaction_id": payload["transaction_id"],
                "generation_reservation_id": payload["generation_reservation_id"],
                "begin_binding_digest": row["binding_digest"],
                "binding": payload["binding"], "authority_id": self.authority["authority_id"],
                "authority_type": self.authority["authority_type"],
                "key_id": self.authority["key_id"], "at": _now()}
        row = self.journal.append_message(payload["transaction_id"], phase="generation",
                                          body=body, state="executing",
                                          previous_digest=row["chain_digest"],
                                          final_binding=payload["binding"])
        return {"generation": _transaction(body, self.key), "state": row["state"],
                "execution_authorization": False}

    def recover(self, payload):
        self._check_common(payload)
        row = self._row_payload(payload)
        if row["state"] not in {"interrupted", "recovering", "executing", "begun"}:
            _fail("RECOVERY_STATE_INVALID")
        if payload.get("binding") != (row["final_binding"] or row["begin_binding"]):
            _fail("RECOVERY_BINDING_CHANGED")
        if self.authority["authority_type"] == "service_resource" and row["transaction_id"] not in self.starts:
            _fail("SERVICE_BASELINE_UNAVAILABLE")
        body = {"schema_version": TRANSACTION_VERSION, "phase": "recover",
                "sequence": row["sequence"] + 1, "previous": row["chain_digest"],
                "transaction_id": row["transaction_id"],
                "authority_id": self.authority["authority_id"],
                "authority_type": self.authority["authority_type"],
                "key_id": self.authority["key_id"], "issued_at": _now(),
                "expires_at": row["expires_at"], "binding": row["final_binding"] or row["begin_binding"],
                "boundary": payload["boundary"], "limits": payload["limits"],
                "enforcement": "allocation_time", "measurement": None,
                "reservation": row["reservation"],
                "generation_reservation_id": row["generation_reservation_id"]}
        row = self.journal.append_message(row["transaction_id"], phase="recover", body=body,
                                          state="recovering", previous_digest=row["chain_digest"])
        return {"transaction": _transaction(body, self.key), "state": row["state"],
                "execution_authorization": False}

    def finish_prepare(self, payload):
        required = {"transaction_id", "binding", "boundary", "limits", "measurement",
                    "terminal"}
        if set(payload) != required:
            _fail("FINALIZATION_REQUEST_INVALID")
        row = self.journal.get(payload["transaction_id"])
        binding = row["final_binding"] or row["begin_binding"]
        if payload["binding"] != binding or payload["boundary"] != self.boundary:
            _fail("FINALIZATION_BINDING_CHANGED")
        if row["state"] == "finalizing":
            messages = self.journal.messages(row["transaction_id"])
            finish = [item for item in messages if item["phase"] == "finish"]
            if len(finish) == 1:
                return {"transaction": _transaction(finish[0]["body"], self.key),
                        "state": row["state"], "execution_authorization": False}
        if row["state"] not in {"executing", "recovering", "begun"}:
            _fail("FINALIZATION_STATE_INVALID")
        if not isinstance(payload["measurement"], dict) or not isinstance(payload["terminal"], dict):
            _fail("FINALIZATION_MEASUREMENT_INVALID")
        if self.authority["authority_type"] == "service_resource":
            start = self.starts.get(row["transaction_id"])
            measured = self.adapter.finalize(payload["limits"], start)
            expected_measurements = {
                "service_cpu_usec": measured["cpu_usec"],
                "service_memory_peak_bytes": measured["memory_peak_bytes"],
                "service_process_peak": measured["process_peak"],
            }
            if any(payload["measurement"].get(key) != value
                   for key, value in expected_measurements.items()):
                _fail("SERVICE_MEASUREMENT_CHANGED")
        elif not self.adapter.supported:
            _fail("PHYSICAL_QUOTA_UNAVAILABLE")
        issued = _now()
        measurement = payload["measurement"]
        terminal = payload["terminal"]
        body = {"schema_version": TRANSACTION_VERSION, "phase": "finish",
                "sequence": row["sequence"] + 1, "previous": row["chain_digest"],
                "transaction_id": row["transaction_id"],
                "authority_id": self.authority["authority_id"],
                "authority_type": self.authority["authority_type"],
                "key_id": self.authority["key_id"], "issued_at": issued,
                "expires_at": row["expires_at"], "binding": binding,
                "boundary": self.boundary, "limits": payload["limits"],
                "enforcement": "allocation_time", "measurement": measurement,
                "reservation": row["reservation"],
                "generation_reservation_id": row["generation_reservation_id"]}
        row = self.journal.append_message(row["transaction_id"], phase="finish", body=body,
                                          state="finalizing", previous_digest=row["chain_digest"],
                                          final_binding=binding, terminal_record=terminal)
        return {"transaction": _transaction(body, self.key), "state": row["state"],
                "execution_authorization": False}

    def finish_commit(self, payload):
        if set(payload) != {"transaction_id", "finish_digest"}:
            _fail("COMMIT_REQUEST_INVALID")
        row = self.journal.get(payload["transaction_id"])
        if row["state"] == "completed" and row["terminal_digest"] == payload["finish_digest"]:
            return {"state": row["state"], "terminal_digest": row["terminal_digest"],
                    "execution_authorization": False}
        if row["state"] != "finalizing" or row["chain_digest"] != payload["finish_digest"]:
            _fail("COMMIT_STATE_INVALID")
        row = self.journal.transition(row["transaction_id"], "completed")
        return {"state": row["state"], "terminal_digest": row["chain_digest"],
                "execution_authorization": False}

    def abort(self, payload):
        if set(payload) != {"transaction_id", "reason"} or not isinstance(payload["reason"], str):
            _fail("ABORT_REQUEST_INVALID")
        row = self.journal.get(payload["transaction_id"])
        if row["state"] in {"completed", "aborted", "expired", "revoked"}:
            return {"state": row["state"], "execution_authorization": False}
        row = self.journal.transition(row["transaction_id"], "aborted")
        return {"state": row["state"], "reason": payload["reason"],
                "execution_authorization": False}


def load_config(path):
    value = p.load_json(path, limit=64 * 1024)
    required = {"authority", "executor", "boundary", "reservation", "journal_path",
                "private_key_path", "endpoint", "development_only"}
    if set(value) - (required | {"trust_policy"}) or not required <= set(value):
        _fail("CONFIG_INVALID")
    return value


def serve(config, *, once=False):
    engine = AuthorityEngine(config)
    executor = {"key_id": config["executor"]["executor_id"],
                "public_key": config["executor"]["public_key"]}
    server = AuthorityServer(endpoint=config["endpoint"], authority=config["authority"],
                             executor=executor, private_key=engine.key,
                             journal=engine.journal, handler=engine.handle, once=once)
    try:
        server.serve()
    finally:
        engine.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    try:
        serve(load_config(args.config), once=args.once)
    except (OSError, ValueError, KeyError, TypeError, ImportError, TransportError, JournalError, p.PolicyError) as exc:
        print("P4 accounting authority blocked:", str(exc) if str(exc).startswith("P4_") else "P4_ACCOUNTING_SERVICE_ERROR")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
