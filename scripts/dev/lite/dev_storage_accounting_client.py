"""Case-runner integration for paired physical/service accounting authorities."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
import re
import secrets

import dev_storage_accounting_authority as authority
import dev_storage_accounting_protocol as protocol
import dev_storage_policy as p
from dev_storage_accounting_transport import AuthorityClient


CONFIG_VERSION = "pocketlab-lite.p4-accounting-client/v1"
KINDS = ("physical_backing", "service_resource")
HEX64 = re.compile(r"^[a-f0-9]{64}$")
HEX32 = re.compile(r"^[a-f0-9]{32}$")
BOUNDARY_FIELDS = ("boundary_identity", "storage_identity", "mount_identity",
                   "source_identity", "destination_identity", "workspace",
                   "filesystem_type", "authority_mode", "semantics")


def _fail(reason):
    raise p.PolicyError("P4_ACCOUNTING_CLIENT_" + reason)


def _now():
    return p.utc(datetime.now(timezone.utc).isoformat())


def _load_private(path):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        _fail("EXECUTOR_KEY_INVALID")
    raw = path.read_bytes()
    if len(raw) != 32:
        _fail("EXECUTOR_KEY_INVALID")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        key = Ed25519PrivateKey.from_private_bytes(raw)
        public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    except (ImportError, ValueError, TypeError) as exc:
        raise p.PolicyError("P4_ACCOUNTING_CLIENT_KEY_UNAVAILABLE") from exc
    return key, public.hex(), hashlib.sha256(public).hexdigest()


def _entry(value, kind):
    if not isinstance(value, dict) or set(value) != {"authority", "endpoint", "boundary", "reservation"}:
        _fail("CONFIG_INVALID")
    trust = value["authority"]
    authority.validate_trust(trust)
    if trust["authority_type"] != kind:
        _fail("AUTHORITY_TYPE_CHANGED")
    boundary = value["boundary"]
    if not isinstance(boundary, dict) or boundary.get("authority_mode") != "dedicated":
        _fail("BOUNDARY_INVALID")
    if not isinstance(value["reservation"], dict):
        _fail("RESERVATION_INVALID")
    if any(key not in value["boundary"] for key in BOUNDARY_FIELDS):
        _fail("BOUNDARY_INVALID")
    if value["boundary"]["boundary_identity"] != trust["boundary_identity"]:
        _fail("BOUNDARY_TRUST_CHANGED")
    if set(value["reservation"]) != {"initial_bytes", "capacity_bytes",
                                      "reserved_incremental_bytes", "minimum_free_bytes",
                                      "minimum_free_inodes"}:
        _fail("RESERVATION_INVALID")
    if any(type(item) is not int or item < 0 for item in value["reservation"].values()):
        _fail("RESERVATION_INVALID")
    return value


def boundary_claim(value):
    if not isinstance(value, dict) or any(key not in value for key in BOUNDARY_FIELDS):
        _fail("BOUNDARY_INVALID")
    return {key: value[key] for key in BOUNDARY_FIELDS}


def terminal_binding(observation):
    """Derive the non-circular terminal identities from P3/effect evidence."""
    if not isinstance(observation, dict):
        _fail("TERMINAL_OBSERVATION_INVALID")
    required = ("observation_digest", "receipt_digest", "plan_id", "approval_id")
    if any(not isinstance(observation.get(key), str)
           or not HEX64.fullmatch(observation[key]) for key in required):
        _fail("TERMINAL_OBSERVATION_INVALID")
    from dev_storage_actual_accounting import effect_digest
    preservation = {key: observation.get(key) for key in
                    ("preservation_before_digest", "preservation_after_digest",
                     "preservation_complete", "preservation_status")}
    stable = {key: value for key, value in observation.items()
              if key not in {"observation_digest", "resource_observation_identity"}}
    return {"terminal_state_digest": p.digest(stable),
            "lifecycle_receipt_digest": observation["receipt_digest"],
            "plan_id": observation["plan_id"],
            "approval_id": observation["approval_id"],
            "effect_digest": effect_digest(observation),
            "preservation_digest": p.digest(preservation)}


def measurements_from_case(actual, resources, observation, reservations):
    """Build transport payloads while preserving physical/service separation.

    The authority, not this helper, is authoritative for enforced service
    counters and physical quota state.  Values here are only the exact
    terminal binding offered to each authority; an authority rejects any
    mismatch or unsupported category at finalization.
    """
    if not isinstance(actual, dict) or not isinstance(resources, dict):
        _fail("MEASUREMENT_INPUT_INVALID")
    accounting = actual.get("accounting", actual)
    peaks = accounting.get("peaks", {})
    initial = accounting.get("initial", {}).get("allocated", 0)
    final = accounting.get("terminal", {}).get("allocated", 0)
    absolute_peak = peaks.get("aggregate_absolute_bytes", 0)
    resource = {"cpu_usec": resources.get("cpu_usec", 0),
                "peak_memory_bytes": resources.get("peak_memory_bytes", 0),
                "peak_processes": resources.get("peak_processes", 0)}
    terminal = terminal_binding(observation)
    result = {}
    for kind in KINDS:
        reservation = reservations[kind]
        physical = kind == "physical_backing"
        if physical:
            category = {name: 0 for name in protocol.CATEGORIES}
            category.update({
                "artifact": peaks.get("producer_state_bytes", 0),
                "temporary": peaks.get("temporary_bytes", 0),
                "staging": peaks.get("staging_bytes", 0),
                "archive_restore": peaks.get("archive_restore_bytes", 0),
            })
            storage = {"initial_bytes": initial, "final_bytes": final,
                       "absolute_peak_bytes": absolute_peak,
                       "incremental_peak_bytes": max(0, absolute_peak - initial),
                       "capacity_bytes": reservation["capacity_bytes"],
                       "minimum_free_bytes": reservation["minimum_free_bytes"],
                       "minimum_free_inodes": reservation["minimum_free_inodes"]}
        else:
            category = {name: 0 for name in protocol.CATEGORIES}
            storage = {"initial_bytes": 0, "final_bytes": 0,
                       "absolute_peak_bytes": 0, "incremental_peak_bytes": 0,
                       "capacity_bytes": 0, "minimum_free_bytes": 0,
                       "minimum_free_inodes": 0}
        result[kind] = {**storage, "residual_bytes": 0,
                        "residual_processes": 0,
                        "service_cpu_usec": resource["cpu_usec"] if not physical else 0,
                        "service_memory_peak_bytes": resource["peak_memory_bytes"] if not physical else 0,
                        "service_process_peak": resource["peak_processes"] if not physical else 0,
                        "category_peaks": category, "violations": [],
                        "unsupported_conditions": [], **terminal}
    return result


class PairTransaction:
    def __init__(self, client, *, transaction_id, reservation_id, expected,
                 begin_expected, boundaries, budgets, reservations, begins, expires_at):
        self.client = client
        self.transaction_id = transaction_id
        self.reservation_id = reservation_id
        self.expected = expected
        self.begin_expected = begin_expected
        self.boundaries = boundaries
        self.budgets = budgets
        self.reservations = reservations
        self.begins = begins
        self.expires_at = expires_at
        self.generations = {}
        self.recoveries = {kind: [] for kind in KINDS}
        self.finishes = {}
        self.committed = False

    def finalize_generation(self, binding):
        if not isinstance(binding, dict):
            _fail("GENERATION_BINDING_INVALID")
        required = {
                "case_id", "qualification_run_id", "executor_id", "source_head", "source_tree",
                "producer_id", "artifact_class", "profile_id", "operation", "workspace",
                "contract_digest", "resource_scope_identity", "producer_run_id",
                "artifact_generation"}
        if set(binding) not in (required, required | {"qualification_context_digest"}):
            _fail("GENERATION_BINDING_INVALID")
        for kind in KINDS:
            self.generations[kind] = self.client.clients[kind].request(
                "generation-finalize", {"transaction_id": self.transaction_id,
                                         "generation_reservation_id": self.reservation_id,
                                         "binding": binding})["generation"]
        self.expected = dict(binding)
        return dict(self.generations)

    def recover(self, *, boundary=None, limits=None):
        for kind in KINDS:
            entry = self.client.entries[kind]
            result = self.client.clients[kind].request("recover", {
                "transaction_id": self.transaction_id,
                "binding": self.expected,
                "boundary": boundary or self.boundaries[kind],
                "limits": limits or self.budgets[kind],
                "reservation": self.reservations[kind],
                "generation_reservation_id": self.reservation_id,
                "expires_at": self.expires_at,
            })
            self.recoveries[kind].append(result["transaction"])

    def finish(self, *, measurements, terminal_bindings, now=None):
        if set(measurements) != set(KINDS) or set(terminal_bindings) != set(KINDS):
            _fail("PAIR_FINALIZATION_REQUIRED")
        try:
            for kind in KINDS:
                self.finishes[kind] = self.client.clients[kind].request(
                    "finish-prepare", {
                        "transaction_id": self.transaction_id,
                        "binding": self.expected,
                        "boundary": self.boundaries[kind],
                        "limits": self.budgets[kind],
                        "measurement": measurements[kind],
                        "terminal": terminal_bindings[kind],
                    })["transaction"]
        except Exception:
            self.abort("paired-finalization-failed")
            raise
        transactions = {
            kind: {"begin": self.begins[kind],
                   "generation": self.generations.get(kind),
                   "recovery": self.recoveries[kind],
                   "finish": self.finishes[kind]}
            for kind in KINDS
        }
        transactions = {kind: value for kind, value in transactions.items()
                        if value["generation"] is not None}
        if set(transactions) != set(KINDS):
            _fail("GENERATION_RESERVATION_REQUIRED")
        try:
            protocol.verify_pair(
                transactions, expected=self.expected, boundaries=self.boundaries,
                authorities={kind: self.client.entries[kind]["authority"] for kind in KINDS},
                budgets=self.budgets, terminal_bindings=terminal_bindings,
                now=now or _now(),
                begin_expected=self.begin_expected)
        except Exception:
            self.abort("paired-finalization-verification-failed")
            raise
        for kind in KINDS:
            digest = p.digest(self.finishes[kind])
            self.client.clients[kind].request("finish-commit", {
                "transaction_id": self.transaction_id, "finish_digest": digest})
        self.committed = True
        return transactions

    def abort(self, reason):
        for kind in KINDS:
            try:
                self.client.clients[kind].request(
                    "abort", {"transaction_id": self.transaction_id, "reason": reason})
            except p.PolicyError:
                # An unresolved authority state is a hard failure for callers;
                # retaining the original error is safer than pretending abort.
                pass

    def evidence(self):
        if not self.committed:
            _fail("PAIR_NOT_COMMITTED")
        transactions = {
            kind: {"begin": self.begins[kind], "generation": self.generations[kind],
                   "recovery": self.recoveries[kind], "finish": self.finishes[kind]}
            for kind in KINDS}
        return {"schema_version": "pocketlab-lite.p4-paired-accounting/v1",
                "transaction_id": self.transaction_id,
                "generation_reservation_id": self.reservation_id,
                "transactions": transactions,
                "pair_digest": p.digest(transactions),
                "execution_authorization": False}


class PairedAccountingClient:
    def __init__(self, config, *, executor_private_key=None):
        if (not isinstance(config, dict)
                or config.get("schema_version") != CONFIG_VERSION
                or config.get("development_only") is not True):
            _fail("CONFIG_INVALID")
        if set(config.get("authorities", {})) != set(KINDS):
            _fail("DUAL_AUTHORITY_REQUIRED")
        executor = config.get("executor")
        if not isinstance(executor, dict) or set(executor) != {"executor_id", "public_key"}:
            _fail("EXECUTOR_CONFIG_INVALID")
        self.executor_id = executor["executor_id"]
        self.executor_public_key = executor["public_key"]
        if not HEX64.fullmatch(self.executor_id or "") or not isinstance(self.executor_public_key, str):
            _fail("EXECUTOR_CONFIG_INVALID")
        if executor_private_key is None:
            path = config.get("executor_private_key_path")
            if not path:
                _fail("EXECUTOR_KEY_REQUIRED")
            executor_private_key, public, key_id = _load_private(path)
            if public != self.executor_public_key or key_id != self.executor_id:
                _fail("EXECUTOR_KEY_ID_CHANGED")
        self.entries = {kind: _entry(config["authorities"][kind], kind) for kind in KINDS}
        keys = {self.entries[k]["authority"]["key_id"] for k in KINDS}
        ids = {self.entries[k]["authority"]["authority_id"] for k in KINDS}
        if len(keys) != 2 or len(ids) != 2:
            _fail("DUAL_AUTHORITY_NOT_INDEPENDENT")
        self.clients = {
            kind: AuthorityClient(endpoint=self.entries[kind]["endpoint"],
                                  authority=self.entries[kind]["authority"],
                                  executor_id=self.executor_id,
                                  private_key=executor_private_key)
            for kind in KINDS}

    @classmethod
    def from_path(cls, path, *, executor_private_key=None):
        value = p.load_json(path, limit=128 * 1024)
        p.validate_schema("p4-accounting-client", value)
        return cls(value, executor_private_key=executor_private_key)

    def capabilities(self):
        return {kind: self.clients[kind].request("capabilities", {}) for kind in KINDS}

    def verify_pair_evidence(self, evidence, *, expected, budgets,
                             terminal_bindings, now):
        if (not isinstance(evidence, dict)
                or set(evidence) != {"schema_version", "transaction_id",
                                      "generation_reservation_id", "transactions",
                                      "pair_digest", "execution_authorization"}
                or evidence["schema_version"] != "pocketlab-lite.p4-paired-accounting/v1"
                or evidence["execution_authorization"] is not False
                or evidence["pair_digest"] != p.digest(evidence["transactions"])
                or not isinstance(evidence["transactions"], dict)):
            _fail("EVIDENCE_INVALID")
        if not HEX64.fullmatch(evidence["transaction_id"] or ""):
            _fail("EVIDENCE_TRANSACTION_INVALID")
        if not HEX32.fullmatch(evidence["generation_reservation_id"] or ""):
            _fail("EVIDENCE_GENERATION_INVALID")
        boundaries = {kind: boundary_claim(self.entries[kind]["boundary"]) for kind in KINDS}
        authorities = {kind: self.entries[kind]["authority"] for kind in KINDS}
        begin_expected = {}
        for kind in KINDS:
            transaction = evidence["transactions"].get(kind)
            if (not isinstance(transaction, dict)
                    or not isinstance(transaction.get("begin"), dict)
                    or not isinstance(transaction.get("generation"), dict)
                    or not isinstance(transaction.get("finish"), dict)
                    or not isinstance(transaction.get("recovery"), list)):
                _fail("EVIDENCE_TRANSACTION_INVALID")
            if transaction["begin"].get("body", {}).get("transaction_id") != evidence["transaction_id"]:
                _fail("EVIDENCE_TRANSACTION_CHANGED")
            if transaction.get("generation", {}).get("body", {}).get(
                    "generation_reservation_id") != evidence["generation_reservation_id"]:
                _fail("EVIDENCE_GENERATION_CHANGED")
            begin_binding = transaction["begin"].get("body", {}).get("binding")
            if not isinstance(begin_binding, dict):
                _fail("EVIDENCE_TRANSACTION_INVALID")
            begin_expected[kind] = begin_binding
        result = protocol.verify_pair(
            evidence["transactions"], expected=expected, boundaries=boundaries,
            authorities=authorities, budgets=budgets,
            terminal_bindings=terminal_bindings, now=now,
            begin_expected=begin_expected)
        if any(result[kind]["transaction_id"] != evidence["transaction_id"]
               for kind in KINDS):
            _fail("EVIDENCE_TRANSACTION_CHANGED")
        return result

    def reserve_and_begin(self, *, expected, budgets, expires_at=None):
        if not isinstance(expected, dict) or not isinstance(budgets, dict):
            _fail("RESERVATION_INPUT_INVALID")
        if set(budgets) != set(KINDS):
            _fail("DUAL_BUDGET_REQUIRED")
        reservation_id = secrets.token_hex(16)
        transaction_id = secrets.token_hex(32)
        begin_expected = {**expected, "producer_run_id": reservation_id,
                          "artifact_generation": reservation_id}
        expires_at = expires_at or p.utc((p.instant(_now()) + timedelta(minutes=30)).isoformat())
        boundaries = {kind: boundary_claim(self.entries[kind]["boundary"]) for kind in KINDS}
        reservations = {kind: self.entries[kind]["reservation"] for kind in KINDS}
        begins = {}
        successful = []
        try:
            for kind in KINDS:
                common = {"transaction_id": transaction_id, "binding": begin_expected,
                          "boundary": boundaries[kind], "limits": budgets[kind],
                          "reservation": reservations[kind],
                          "generation_reservation_id": reservation_id,
                          "expires_at": expires_at}
                self.clients[kind].request("reserve", common)
                begins[kind] = self.clients[kind].request("begin", common)["transaction"]
                successful.append(kind)
        except Exception:
            for kind in successful:
                try:
                    self.clients[kind].request("abort", {
                        "transaction_id": transaction_id,
                        "reason": "paired-admission-failed"})
                except p.PolicyError:
                    pass
            raise
        return PairTransaction(self, transaction_id=transaction_id,
                               reservation_id=reservation_id, expected=expected,
                               begin_expected=begin_expected,
                               boundaries=boundaries, budgets=budgets,
                               reservations=reservations, begins=begins,
                               expires_at=expires_at)
