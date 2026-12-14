"""Durable cross-producer dependency and reverse-reference authority.

This registry records authenticated producer publication relationships. It is
not a lifecycle executor and it never grants an operation. Records are
immutable, descriptor-relative and retained when a publication is interrupted;
unknown records, partial records and ambiguous endpoints fail closed.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import os
import re
import secrets
from pathlib import Path

import dev_storage_policy as p
import dev_storage_observation as observation
import dev_storage_profiles as profiles
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
from dev_storage_receipts import atomic_record, lock, record

SCHEMA = "p4-reference-dependency"
VERSION = "pocketlab-lite.p4-reference-dependency/v1"
REGISTRY = ".pocketlab-dev/p4-reference-dependencies"
TRANSACTIONS = "transactions"
TRANSACTION_VERSION = "pocketlab-lite.p4-reference-transaction/v1"
MAX_RELATIONS = 4096
MAX_RECORD = 64 * 1024
RELATION_TYPES = frozenset({
    "publication_dependency", "active_reference", "retained_reference",
    "component_ownership", "installed_tool_dependency", "executable_dependency",
    "environment_dependency", "promotion_dependency", "audit_dependency",
    "recovery_dependency", "replacement_lineage", "interrupted_publication",
    "reference_coverage",
})
PUBLICATION_RELATION_TYPES = frozenset({"publication_dependency", "component_ownership"})
STATES = frozenset({"active", "retained", "released", "interrupted"})
TRANSACTION_OPERATIONS = frozenset({"acquire", "release"})
MAX_SCOPE = 64
PROFILE_CLASSES = {
    profiles.SMALL: "deterministic-completion-summary",
    profiles.TREE: "sanitized-test-report-tree",
    profiles.PACKAGE: profiles.PACKAGE_CLASS,
    profiles.CACHE: profiles.CACHE_CLASS,
}


def _hex(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def _run(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", value) is not None


def _session_identity(value):
    """Validate a process identity without treating a PID as sufficient."""
    if not isinstance(value, dict) or set(value) != {
            "pid", "start_ticks", "group", "session", "boot", "scope"}:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_INVALID")
    if (not isinstance(value["pid"], int) or value["pid"] <= 0
            or not isinstance(value["start_ticks"], int) or value["start_ticks"] < 0
            or not isinstance(value["group"], int) or value["group"] <= 0
            or not isinstance(value["session"], int) or value["session"] <= 0
            or not _hex(value["boot"])
            or value["scope"] not in {"process-only", "process-group"}):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_INVALID")
    return value


def _current_session_identity():
    from dev_storage_child_session import boot_identity, process

    current = process(os.getpid())
    if current is None or current.get("zombie"):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_UNCERTAIN")
    return {**{key: current[key] for key in ("pid", "start_ticks", "group", "session")},
            "boot": boot_identity(), "scope": "process-only"}


def _coverage_scope(owner):
    """Return the source-derived supported consumer scope for one owner.

    Coverage is valid only when the executable census and its checked-in
    contract agree.  This keeps the assertion bounded and prevents arbitrary
    callers from turning a participant list into a completeness claim.
    """
    import dev_storage_consumer_census as census

    contract = p.load_json(Path(__file__).resolve().parents[3] / census.CONTRACT)
    p.validate_schema("p4-consumer-census", contract)
    source_entries = census.entries()
    if (contract.get("consumers") != source_entries
            or contract.get("entry_points") != census.ENTRYPOINTS
            or not census.validate_source_paths()):
        raise p.PolicyError("P4_REFERENCE_COVERAGE_CENSUS_CHANGED")
    target = endpoint_for_owner(owner)
    matches = []
    for entry in source_entries:
        if entry["producer_id"] != target["producer_id"]:
            continue
        if any(artifact["artifact_class"] == target["artifact_class"]
               and artifact["profile"] == target["profile_id"]
               for artifact in entry["artifacts"]):
            matches.append(entry)
    if not matches:
        raise p.PolicyError("P4_REFERENCE_COVERAGE_SCOPE_UNSUPPORTED")
    participants = sorted({consumer for entry in matches for consumer in entry["consumer_ids"]})
    census_digest = p.digest({"schema_version": census.VERSION,
                              "entry_points": contract["entry_points"],
                              "consumers": matches})
    return {"target": target, "participants": participants,
            "census_digest": census_digest, "entries": matches}


def _endpoint(*, identity_kind, producer_id, run_id, artifact_class, profile_id,
              workspace, root_identity, artifact_identity):
    endpoint = {"identity_kind": identity_kind, "producer_id": producer_id,
                "run_id": run_id, "artifact_class": artifact_class,
                "profile_id": profile_id, "workspace": workspace,
                "root_identity": root_identity,
                "artifact_identity": artifact_identity}
    p.validate_schema(SCHEMA, {"schema_version": VERSION, "relation_id": "0" * 64,
                               "relation_type": "publication_dependency", "state": "active",
                               "source": endpoint, "target": endpoint,
                               "lineage": {"lineage_digest": "0" * 64,
                                           "plan_id": None, "receipt_id": None},
                               "created_at": "2026-01-01T00:00:00Z",
                               "execution_authorization": False})
    return endpoint


def _check_endpoint(endpoint, *, target=None):
    """Validate endpoint semantics beyond the JSON field schema."""
    if not isinstance(endpoint, dict):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ENDPOINT_INVALID")
    if endpoint["identity_kind"] == "artifact-root":
        if (endpoint["root_identity"] is None
                or endpoint["artifact_class"] not in profiles.classes_for(endpoint["producer_id"])
                or endpoint["profile_id"] != profiles.profile_for_class(
                    endpoint["producer_id"], endpoint["artifact_class"])):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ENDPOINT_INVALID")
        expected = p.digest([endpoint["producer_id"], endpoint["run_id"],
                             endpoint["artifact_class"], endpoint["profile_id"],
                             endpoint["workspace"], endpoint["root_identity"]])
        if endpoint["artifact_identity"] != expected:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
    if endpoint["identity_kind"] == "consumer-session":
        if endpoint["root_identity"] is not None:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ENDPOINT_INVALID")
        if target is None:
            return endpoint
        expected = p.digest([endpoint["producer_id"], endpoint["run_id"], target])
        if (endpoint["artifact_class"] != "consumer-session"
                or endpoint["profile_id"] != "p4-consumer-session/v1"
                or endpoint["workspace"] != target["workspace"]
                or endpoint["artifact_identity"] != expected):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
    return endpoint


def endpoint_for_owner(owner):
    """Build the exact target identity for a producer-owned artifact."""
    if not isinstance(owner, dict):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_OWNER_INVALID")
    profile = owner.get("profile")
    artifact_class = owner.get("artifact_class") or PROFILE_CLASSES.get(profile)
    # Some producer owner records intentionally carry the artifact class but
    # omit the derived profile.  The dependency endpoint is still exact when
    # that class maps to one registered profile; requiring callers to invent a
    # profile would make descriptor-bound package readback fail before it can
    # verify the producer-owned record.  Reject ambiguous or unknown classes
    # rather than accepting a caller-supplied fallback.
    if profile is None and artifact_class is not None:
        matches = [candidate for candidate, value in PROFILE_CLASSES.items()
                   if value == artifact_class]
        if len(matches) == 1:
            profile = matches[0]
    required = (owner.get("producer_id"), owner.get("run_id"), artifact_class,
                profile, owner.get("workspace"), owner.get("root_identity"))
    if (not all(isinstance(value, str) and value for value in required)
            or not _hex(owner["workspace"]) or not _hex(owner["root_identity"])
            or not _run(owner["run_id"])
            or artifact_class not in profiles.classes_for(owner["producer_id"])
            or profile != profiles.profile_for_class(owner["producer_id"], artifact_class)):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_OWNER_INVALID")
    return _endpoint(
        identity_kind="artifact-root", producer_id=owner["producer_id"],
        run_id=owner["run_id"], artifact_class=artifact_class,
        profile_id=profile, workspace=owner["workspace"],
        root_identity=owner["root_identity"],
        artifact_identity=p.digest([owner["producer_id"], owner["run_id"],
                                    artifact_class, profile, owner["workspace"],
                                    owner["root_identity"]]))


def source_endpoint(owner, source_identity, source_kind, *, producer_id=None,
                    run_id=None, artifact_class="upstream-source",
                    profile_id="p4-authenticated-source/v1", workspace=None,
                    root_identity=None):
    if not _hex(source_identity) or not isinstance(source_kind, str):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SOURCE_INVALID")
    target = endpoint_for_owner(owner)
    values = {"producer_id": producer_id or target["producer_id"],
              "run_id": run_id or target["run_id"],
              "artifact_class": artifact_class, "profile_id": profile_id,
              "workspace": workspace or target["workspace"],
              "root_identity": root_identity,
              "artifact_identity": source_identity}
    if (not all(isinstance(value, str) and value for key, value in values.items()
                if key not in {"root_identity"})
            or values["root_identity"] is not None and not _hex(values["root_identity"])
            or not _run(values["run_id"])):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SOURCE_INVALID")
    return _endpoint(identity_kind=source_kind, **values)


def _relation(source, target, *, relation_type, state, at, lineage=None,
              plan_id=None, receipt_id=None, transaction=None):
    if relation_type not in RELATION_TYPES or state not in STATES:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SCOPE_INVALID")
    if target["root_identity"] is None:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TARGET_UNBOUND")
    if lineage is not None and not isinstance(lineage, dict):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_LINEAGE_INVALID")
    values = {
        "plan_id": plan_id if plan_id is not None else (lineage or {}).get("plan_id"),
        "receipt_id": receipt_id if receipt_id is not None else (lineage or {}).get("receipt_id"),
    }
    for key in ("acquisition_id", "coverage_id", "coverage_digest",
                "participant_digest", "census_digest", "external_reader_closure",
                "session_identity"):
        if key in (lineage or {}):
            values[key] = lineage[key]
    if transaction is not None:
        values["transaction"] = transaction
    lineage_digest = _lineage_digest(source, target, relation_type, state, values)
    body = {"schema_version": VERSION, "relation_id": "0" * 64,
            "relation_type": relation_type, "state": state,
            "source": source, "target": target,
            "lineage": {"lineage_digest": lineage_digest, **values},
            "created_at": p.utc(at), "execution_authorization": False}
    body["relation_id"] = p.digest({key: value for key, value in body.items()
                                     if key != "relation_id"})
    p.validate_schema(SCHEMA, body)
    return body


def _lineage_digest(source, target, relation_type, state, values):
    return p.digest({"source": source, "target": target,
                     "relation_type": relation_type, "state": state,
                     "lineage": values})


def _legacy_lineage_digests(row):
    """Return lineage encodings emitted before the C1-A authority fix."""
    lineage = row["lineage"]
    old_body = {"lineage_digest": lineage["lineage_digest"],
                "plan_id": lineage.get("plan_id"),
                "receipt_id": lineage.get("receipt_id")}
    candidates = {
        p.digest({"source": row["source"], "target": row["target"],
                  "relation_type": row["relation_type"], "state": row["state"],
                  "lineage": None}),
        p.digest({"source": row["source"], "target": row["target"],
                  "relation_type": row["relation_type"], "state": row["state"],
                  "lineage": old_body}),
    }
    if row["relation_type"] == "active_reference":
        base = {"lineage_digest": p.digest([
                    row["source"], row["target"], row["source"]["producer_id"],
                    row["source"]["run_id"]]),
                "plan_id": lineage.get("plan_id"),
                "receipt_id": lineage.get("receipt_id")}
        candidates.add(p.digest({"source": row["source"], "target": row["target"],
                                 "relation_type": row["relation_type"], "state": row["state"],
                                 "lineage": base}))
    return candidates


def _check_relation(row):
    p.validate_schema(SCHEMA, row)
    if row["relation_id"] != p.digest({key: value for key, value in row.items()
                                        if key != "relation_id"}):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
    _check_endpoint(row["target"])
    if row["target"]["identity_kind"] != "artifact-root":
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TARGET_INVALID")
    _check_endpoint(row["source"], target=row["target"])
    lineage = row["lineage"]
    values = {key: value for key, value in lineage.items()
              if key != "lineage_digest"}
    expected = _lineage_digest(row["source"], row["target"],
                               row["relation_type"], row["state"], values)
    if (lineage["lineage_digest"] != expected
            and lineage["lineage_digest"] not in _legacy_lineage_digests(row)):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
    transaction = values.get("transaction")
    if transaction is not None:
        if (not isinstance(transaction, dict)
                or set(transaction) != {"transaction_id", "operation",
                                         "participant_count", "participant_index"}
                or not _hex(transaction["transaction_id"])
                or transaction["operation"] not in TRANSACTION_OPERATIONS
                or not isinstance(transaction["participant_count"], int)
                or not 1 <= transaction["participant_count"] <= MAX_SCOPE
                or not isinstance(transaction["participant_index"], int)
                or not 0 <= transaction["participant_index"] < transaction["participant_count"]):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_INVALID")
        if ((transaction["operation"] == "acquire" and row["state"] != "active")
                or (transaction["operation"] == "release" and row["state"] != "released")):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_INVALID")
    if row["relation_type"] == "active_reference":
        if row["source"]["identity_kind"] != "consumer-session":
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CONSUMER_INVALID")
        acquisition_id = lineage.get("acquisition_id")
        if acquisition_id is not None and not _hex(acquisition_id):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ACQUISITION_INVALID")
        session = lineage.get("session_identity")
        if session is not None:
            _session_identity(session)
        version = "v2" if session is not None else "v1"
        if (acquisition_id is not None
                and acquisition_id != p.digest([
                    "p4-consumer-acquisition/" + version, row["source"], row["target"],
                    row["source"]["producer_id"], row["source"]["run_id"]])):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
    if row["relation_type"] == "reference_coverage":
        required = {"coverage_id", "coverage_digest", "participant_digest",
                    "external_reader_closure"}
        if (row["source"]["identity_kind"] != "reference-boundary"
                or not required.issubset(lineage)
                or row["source"]["producer_id"] != "p4-reference-authority"
                or row["source"]["artifact_class"] != "reference-coverage"
                or row["source"]["profile_id"] != "p4-consumer-census/v1"
                or row["source"]["workspace"] != row["target"]["workspace"]
                or lineage["external_reader_closure"] != "bounded-cooperative"):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_COVERAGE_INVALID")
        if "census_digest" in lineage:
            if not _hex(lineage["census_digest"]):
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_COVERAGE_INVALID")
            expected = p.digest(["p4-reference-coverage/v2", row["target"],
                                 lineage["coverage_id"], lineage["participant_digest"],
                                 lineage["census_digest"],
                                 lineage["external_reader_closure"]])
        else:
            expected = p.digest(["p4-reference-coverage/v1", row["target"],
                                 lineage["coverage_id"], lineage["participant_digest"],
                                 lineage["external_reader_closure"]])
        if (lineage["coverage_digest"] != expected
                or row["source"]["artifact_identity"] != expected):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_COVERAGE_INVALID")
    return row


@contextmanager
def _registry(root, *, create=False, shared=False):
    root = Path(root)
    if not root.is_absolute() or root == Path("/"):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ROOT_INVALID")
    with absolute_dir(root) as repo:
        parent, _, name = REGISTRY.rpartition("/")
        @contextmanager
        def private_registry():
            # Namespace parents are repository-owned shared directories; the
            # exact registry directory remains the protected boundary.
            with relative_dir(repo, parent, create=create) as parent_fd:
                with relative_dir(parent_fd, name, create=create, private=True) as fd:
                    yield fd
        registry_context = private_registry()
        try:
            fd = registry_context.__enter__()
        except FileNotFoundError:
            if create:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ROOT_INVALID")
            yield None, None
            return
        try:
            require_private(fd)
            with lock(fd, shared=shared):
                yield repo, fd
        finally:
            registry_context.__exit__(None, None, None)


def _relations(fd):
    if fd is None:
        return []
    rows = []
    with os.scandir(fd) as entries:
        for entry in entries:
            observation.tick()
            if len(rows) >= MAX_RELATIONS:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_LIMIT")
            if entry.name == TRANSACTIONS and entry.is_dir(follow_symlinks=False):
                continue
            if not re.fullmatch(r"[a-f0-9]{64}\.json", entry.name) or not entry.is_file(follow_symlinks=False):
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_UNCERTAIN")
            value = record(fd, entry.name, SCHEMA, limit=MAX_RECORD)
            if value["relation_id"] != entry.name[:-5]:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
            rows.append(_check_relation(value))
    return sorted(rows, key=lambda value: value["relation_id"])


_TRANSACTION_FILE = re.compile(
    r"^(?P<transaction>[a-f0-9]{64})-(?P<state>prepared|active|release-prepared|released|terminal)\.json$")


def _transaction_records(fd):
    """Read immutable consumer transaction phases under the registry lock."""
    if fd is None:
        return []
    try:
        context = relative_dir(fd, TRANSACTIONS, private=True)
        transaction_fd = context.__enter__()
    except FileNotFoundError:
        return []
    try:
        rows = []
        with os.scandir(transaction_fd) as entries:
            for entry in entries:
                observation.tick()
                if len(rows) >= MAX_RELATIONS:
                    raise p.PolicyError("P4_REFERENCE_DEPENDENCY_LIMIT")
                match = _TRANSACTION_FILE.fullmatch(entry.name)
                if not match or not entry.is_file(follow_symlinks=False):
                    raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_UNCERTAIN")
                body = record(transaction_fd, entry.name, "p4-reference-transaction",
                              limit=MAX_RECORD)
                if (body["transaction_id"] != match["transaction"]
                        or body["state"] != match["state"]):
                    raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_CHANGED")
                rows.append(body)
        return sorted(rows, key=lambda value: (value["transaction_id"], value["created_at"], value["state"]))
    finally:
        context.__exit__(None, None, None)


def _persist_transaction(root, body):
    """Append one immutable transaction phase without replacing prior evidence."""
    p.validate_schema("p4-reference-transaction", body)
    name = body["transaction_id"] + "-" + body["state"] + ".json"
    with _registry(root, create=True) as (_, fd):
        with relative_dir(fd, TRANSACTIONS, create=True, private=True) as transaction_fd:
            try:
                existing = record(transaction_fd, name,
                                  "p4-reference-transaction", limit=MAX_RECORD)
            except FileNotFoundError:
                atomic_record(transaction_fd, name, body,
                              schema="p4-reference-transaction", limit=MAX_RECORD)
            else:
                if existing != body:
                    raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_CONFLICT")
    return body


def _persist_relations(root, relations):
    """Persist a bounded batch under one registry lock.

    A partial failure leaves transaction-marked rows on disk.  Projection
    readers treat that transaction as unresolved and remain protective; they
    never infer completion from a partial batch.
    """
    if not relations:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SCOPE_INVALID")
    for relation in relations:
        _check_relation(relation)
    with _registry(root, create=True) as (_, fd):
        existing_rows = _relations(fd)
        known = {row["relation_id"] for row in existing_rows}
        new_ids = {row["relation_id"] for row in relations}
        if len(known | new_ids) > MAX_RELATIONS:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_LIMIT")
        for relation in relations:
            name = relation["relation_id"] + ".json"
            try:
                existing = record(fd, name, SCHEMA, limit=MAX_RECORD)
            except FileNotFoundError:
                atomic_record(fd, name, relation, schema=SCHEMA, limit=MAX_RECORD)
            else:
                if existing != relation:
                    raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CONFLICT")
    return [relation["relation_id"] for relation in relations]


def record_relation(root, relation):
    """Persist one immutable relationship; callers hold their producer locks."""
    return _persist_relations(root, [relation])[0]


def record_publication(root, owner, source_identity, source_kind, *,
                       source_producer=None, source_run=None,
                       source_artifact_class="upstream-source",
                       source_profile="p4-authenticated-source/v1",
                       source_workspace=None, source_root_identity=None,
                       at=None, relation_type="publication_dependency",
                       state="active", lineage=None, plan_id=None,
                       receipt_id=None):
    target = endpoint_for_owner(owner)
    if at is None:
        at = owner.get("completed_at") or owner.get("created_at")
    if not isinstance(at, str):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TIME_INVALID")
    source = source_endpoint(owner, source_identity, source_kind,
                             producer_id=source_producer, run_id=source_run,
                             artifact_class=source_artifact_class,
                             profile_id=source_profile, workspace=source_workspace,
                             root_identity=source_root_identity)
    relation = _relation(source, target, relation_type=relation_type,
                         state=state, at=at, lineage=lineage,
                         plan_id=plan_id, receipt_id=receipt_id)
    return record_relation(root, relation)


def record_link(root, source_owner, target_owner, relation_type, *, state="retained",
                at=None, plan_id=None, receipt_id=None):
    """Persist a direct owner-to-owner lineage without changing authority."""
    source = endpoint_for_owner(source_owner)
    target = endpoint_for_owner(target_owner)
    if at is None:
        at = target_owner.get("completed_at") or target_owner.get("created_at")
    if not isinstance(at, str):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TIME_INVALID")
    relation = _relation(source, target, relation_type=relation_type, state=state,
                         at=at, plan_id=plan_id, receipt_id=receipt_id)
    return record_relation(root, relation)


def _consumer_source(owner, consumer_id, session_id):
    target = endpoint_for_owner(owner)
    if (not isinstance(consumer_id, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", consumer_id)
            or not _hex(session_id)):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CONSUMER_INVALID")
    return _endpoint(
        identity_kind="consumer-session", producer_id=consumer_id,
        run_id=session_id, artifact_class="consumer-session",
        profile_id="p4-consumer-session/v1", workspace=target["workspace"],
        root_identity=None,
        artifact_identity=p.digest([consumer_id, session_id, target]))


def _consumer_reference_relation(owner, consumer_id, session_id, *, at=None,
                                 plan_id=None, acquisition_id=None,
                                 transaction=None, session_identity=None):
    target = endpoint_for_owner(owner)
    source = _consumer_source(owner, consumer_id, session_id)
    if at is None:
        from dev_storage_planning import now_utc
        at = now_utc()
    if session_identity is not None:
        _session_identity(session_identity)
    version = "v2" if session_identity is not None else "v1"
    acquisition_id = acquisition_id or p.digest([
        "p4-consumer-acquisition/" + version, source, target, consumer_id, session_id])
    if not _hex(acquisition_id):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ACQUISITION_INVALID")
    lineage = {"acquisition_id": acquisition_id,
               "plan_id": plan_id or p.digest([consumer_id, session_id]),
               "receipt_id": None}
    if session_identity is not None:
        lineage["session_identity"] = session_identity
    relation = _relation(source, target, relation_type="active_reference", state="active",
                         at=at, lineage=lineage, plan_id=lineage["plan_id"],
                         transaction=transaction)
    return relation


def _check_acquisition_reuse(root, relations):
    existing = list_relations(root)
    for relation in relations:
        acquisition_id = relation["lineage"].get("acquisition_id")
        matching = [row for row in existing
                    if row["relation_type"] == "active_reference"
                    and row["lineage"].get("acquisition_id") == acquisition_id]
        if any(row["state"] == "released" for row in matching):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CONFLICT")
        active = [row for row in matching if row["state"] == "active"]
        if active and active != [relation]:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CONFLICT")


def record_consumer_reference(root, owner, consumer_id, session_id, *, at=None,
                              plan_id=None, acquisition_id=None, _transaction=None,
                              session_identity=None):
    """Record an exact active reader session; stale active rows remain protective."""
    relation = _consumer_reference_relation(
        owner, consumer_id, session_id, at=at, plan_id=plan_id,
        acquisition_id=acquisition_id, transaction=_transaction,
        session_identity=session_identity)
    _check_acquisition_reuse(root, [relation])
    _persist_relations(root, [relation])
    return relation


def _release_relation(root, relation, *, at=None, transaction=None, terminal_evidence=None):
    """Publish a terminal release; an unreleased active row remains fail-closed."""
    if (not isinstance(relation, dict) or relation.get("relation_type") != "active_reference"
            or relation.get("state") != "active"):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_INVALID")
    _check_relation(relation)
    if at is None:
        from dev_storage_planning import now_utc
        at = now_utc()
    acquisition_id = relation["lineage"].get("acquisition_id") or relation["relation_id"]
    session = relation["lineage"].get("session_identity")
    if session is not None:
        _session_identity(session)
        try:
            current = _current_session_identity()
        except p.PolicyError:
            current = None
        if current != session:
            if (not isinstance(terminal_evidence, dict)
                    or terminal_evidence.get("state") != "verified-terminal"
                    or terminal_evidence.get("session_identity") != session
                    or terminal_evidence.get("remaining") != 0
                    or terminal_evidence.get("evidence_digest") != p.digest([
                        "p4-terminal-session/v1", session, 0])):
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_CHANGED")
    with _registry(root, create=False) as (_, fd):
        rows = _relations(fd)
        original = [row for row in rows if row["relation_id"] == relation["relation_id"]]
        if original != [relation]:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_UNKNOWN")
        releases = [row for row in rows
                    if row["relation_type"] == "active_reference"
                    and row["state"] == "released"
                    and row["source"] == relation["source"]
                    and row["target"] == relation["target"]
                    and (row["lineage"].get("acquisition_id") == acquisition_id
                         or ("acquisition_id" not in row["lineage"]
                             and _reference_key(row) == _reference_key(relation)))]
        if releases:
            if len(releases) != 1:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_CONFLICT")
            return releases[0]
    release_lineage = {"acquisition_id": acquisition_id}
    if session is not None:
        release_lineage["session_identity"] = session
    released = _relation(relation["source"], relation["target"],
                         relation_type="active_reference", state="released", at=at,
                         lineage=release_lineage,
                         plan_id=relation["lineage"]["plan_id"],
                         receipt_id=relation["lineage"]["receipt_id"],
                         transaction=transaction)
    _persist_relations(root, [released])
    return released


def release_consumer_reference(root, relation, *, at=None):
    return _release_relation(root, relation, at=at)


def _reference_key(row):
    lineage = row["lineage"]
    if "acquisition_id" not in lineage:
        # Compatibility key for records written before acquisition IDs were
        # introduced.  It is only used after the exact stored active row has
        # been located; it is never sufficient to authorize a new release.
        return (p.digest(row["source"]), p.digest(row["target"]),
                row["relation_type"], lineage.get("plan_id"),
                lineage.get("receipt_id"))
    return (p.digest(row["source"]), p.digest(row["target"]), row["relation_type"],
            lineage["acquisition_id"],
            lineage.get("plan_id"), lineage.get("receipt_id"))


def _transaction_body(transaction_id, operation, state, consumer_id, session_id,
                      session_identity, relations, *, at=None, evidence=None,
                      participant_rows=None):
    if at is None:
        from dev_storage_planning import now_utc
        at = now_utc()
    participants = (list(participant_rows) if participant_rows is not None else
                    [{"relation_id": relation["relation_id"],
                      "target_digest": p.digest(relation["target"]),
                      "participant_index": index}
                     for index, relation in enumerate(relations)])
    body = {"schema_version": TRANSACTION_VERSION, "record_type": "consumer-transaction",
            "transaction_id": transaction_id, "operation": operation, "state": state,
            "consumer_id": consumer_id, "session_id": session_id,
            "session_identity": session_identity, "participants": participants,
            "created_at": p.utc(at), "evidence_digest": evidence,
            "execution_authorization": False}
    p.validate_schema("p4-reference-transaction", body)
    return body


def _transaction_groups(rows):
    groups = {}
    for row in rows:
        transaction = row["lineage"].get("transaction")
        if transaction is not None:
            groups.setdefault(transaction["transaction_id"], []).append(row)
    incomplete = set()
    operation = {}
    for transaction_id, group in groups.items():
        counts = {row["lineage"]["transaction"]["participant_count"] for row in group}
        operations = {row["lineage"]["transaction"]["operation"] for row in group}
        indices = {row["lineage"]["transaction"]["participant_index"] for row in group}
        if len(counts) != 1 or len(operations) != 1:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_CONFLICT")
        expected = next(iter(counts))
        if len(group) != expected or indices != set(range(expected)):
            incomplete.add(transaction_id)
        operation[transaction_id] = next(iter(operations))
    return incomplete, operation


def _reference_projection(rows, target, transaction_records=()):
    relevant = [row for row in rows if row["target"] == target]
    # Transactions may span several exact artifacts. Resolve their state
    # from the one durable registry snapshot, not from a target-local slice;
    # otherwise a valid multi-artifact release would remain permanently
    # unresolved on every individual target.
    incomplete_transactions, operations = _transaction_groups(rows)
    target_digest = p.digest(target)
    transaction_targets = {}
    for row in rows:
        transaction = row["lineage"].get("transaction")
        if transaction is not None:
            transaction_targets.setdefault(transaction["transaction_id"], set()).add(
                p.digest(row["target"]))
    incomplete_transactions = {
        transaction_id for transaction_id in incomplete_transactions
        if target_digest in transaction_targets.get(transaction_id, set())
    }
    active = [row for row in relevant
              if row["relation_type"] == "active_reference" and row["state"] == "active"]
    released = [row for row in relevant
                if row["relation_type"] == "active_reference" and row["state"] == "released"]
    active_by_key = {}
    for row in active:
        key = row["lineage"].get("acquisition_id") or row["relation_id"]
        if key in active_by_key and active_by_key[key] != row:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_CONFLICT")
        active_by_key[key] = row
    released_keys = set()
    for row in released:
        transaction = row["lineage"].get("transaction")
        if transaction and transaction["transaction_id"] in incomplete_transactions:
            continue
        key = row["lineage"].get("acquisition_id")
        if key is None:
            matches = [candidate for candidate in active
                       if _reference_key(candidate) == _reference_key(row)]
            if len(matches) != 1:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_UNKNOWN")
            key = matches[0]["lineage"].get("acquisition_id") or matches[0]["relation_id"]
        if key not in active_by_key:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_UNKNOWN")
        if key in released_keys:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_CONFLICT")
        released_keys.add(key)
    durable_unresolved = []
    by_transaction = {}
    for transaction in transaction_records:
        if not any(participant["target_digest"] == p.digest(target)
                   for participant in transaction["participants"]):
            continue
        by_transaction.setdefault(transaction["transaction_id"], []).append(transaction)
    for transaction_id, phases in by_transaction.items():
        states = {phase["state"] for phase in phases}
        if ("prepared" in states and "active" not in states
                and "terminal" not in states) or "release-prepared" in states and "released" not in states:
            durable_unresolved.append(transaction_id)
    return {
        "active": [row for key, row in active_by_key.items() if key not in released_keys],
        "retained": [row for row in relevant
                      if row["state"] == "retained" and row["relation_type"] != "reference_coverage"],
        "incomplete_transactions": sorted(set(incomplete_transactions) | set(durable_unresolved)),
        "transaction_operations": operations,
        "conflicting": [row for row in relevant if row["state"] == "interrupted"],
    }


def active_references(root, target=None):
    """Return active sessions without a matching durable release record."""
    rows = list_relations(root)
    if target is not None:
        if isinstance(target, dict) and "producer_id" in target and "identity_kind" not in target:
            target = endpoint_for_owner(target)
        return _reference_projection(rows, target)["active"]
    result = []
    seen = set()
    for row in rows:
        target_digest = p.digest(row["target"])
        if target_digest not in seen:
            result.extend(_reference_projection(rows, row["target"])["active"])
            seen.add(target_digest)
    return result


@contextmanager
def consumer_scope(root, owners, consumer_id, *, at=None):
    """Hold durable active-reference lineage for the caller's read window."""
    if not isinstance(owners, (list, tuple)) or not owners or len(owners) > MAX_SCOPE:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SCOPE_INVALID")
    unique = {}
    for owner in owners:
        target = endpoint_for_owner(owner)
        unique[target["artifact_identity"]] = owner
    if (not isinstance(consumer_id, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", consumer_id)):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CONSUMER_INVALID")
    # The publication relation is part of the exact producer lineage.  A
    # missing or ambiguous publication cannot be hidden by a new read lease.
    for owner in unique.values():
        require_publication(root, owner)
    session_identity = _current_session_identity()
    # A consumer identity names the role, not an acquisition instance.  The
    # nonce prevents a released session from colliding with a later session
    # that reads the same generation set.
    session_id = p.digest(["p4-consumer-session/v1", consumer_id,
                           sorted(unique), secrets.token_hex(32)])
    transaction_id = p.digest(["p4-consumer-transaction/v1", session_id,
                               "acquire", secrets.token_hex(32)])
    relations = []
    acquired = False
    try:
        participant_count = len(unique)
        relations = [_consumer_reference_relation(
            unique[artifact_identity], consumer_id, session_id, at=at,
            plan_id=p.digest([consumer_id, session_id, artifact_identity]),
            transaction={"transaction_id": transaction_id, "operation": "acquire",
                         "participant_count": participant_count,
                         "participant_index": index},
            session_identity=session_identity)
            for index, artifact_identity in enumerate(sorted(unique))]
        _persist_transaction(root, _transaction_body(
            transaction_id, "acquire", "prepared", consumer_id, session_id,
            session_identity, relations, at=at))
        _check_acquisition_reuse(root, relations)
        _persist_relations(root, relations)
        _persist_transaction(root, _transaction_body(
            transaction_id, "acquire", "active", consumer_id, session_id,
            session_identity, relations, at=at))
        acquired = True
        yield relations
    finally:
        if relations and acquired:
            release_transaction = p.digest(["p4-consumer-transaction/v1", session_id,
                                            "release", secrets.token_hex(32)])
            _persist_transaction(root, _transaction_body(
                release_transaction, "release", "release-prepared", consumer_id,
                session_id, session_identity, relations))
            for index, relation in enumerate(reversed(relations)):
                _release_relation(
                    root, relation, at=at,
                    transaction={"transaction_id": release_transaction, "operation": "release",
                                 "participant_count": len(relations),
                                 "participant_index": index})
            _persist_transaction(root, _transaction_body(
                release_transaction, "release", "released", consumer_id,
                session_id, session_identity, relations))


def session_terminal_evidence(session_identity):
    """Re-observe exact process/group identity for safe reconciliation.

    A process-only consumer has no authoritative child-drain proof, so a
    vanished leader remains uncertain.  A process-group scope can be cleared
    only after a bounded exact group/session scan on the same boot.
    """
    _session_identity(session_identity)
    from dev_storage_child_session import boot_identity, process

    if boot_identity() != session_identity["boot"]:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_UNCERTAIN")
    leader = process(session_identity["pid"])
    if leader is not None:
        if any(leader[key] != session_identity[key]
               for key in ("start_ticks", "group", "session")):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_PID_REUSED")
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_ACTIVE")
    if session_identity["scope"] != "process-group":
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_UNCERTAIN")
    remaining = 0
    with os.scandir("/proc") as entries:
        for entry in entries:
            if not entry.name.isdecimal():
                continue
            row = process(int(entry.name))
            if (row is not None and not row["zombie"]
                    and row["group"] == session_identity["group"]
                    and row["session"] == session_identity["session"]):
                remaining += 1
    if remaining:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_ACTIVE")
    evidence = {"state": "verified-terminal", "session_identity": session_identity,
                "remaining": 0,
                "evidence_digest": p.digest(["p4-terminal-session/v1", session_identity, 0])}
    return evidence


def reconcile_consumer_transaction(root, transaction_id, *, terminal_evidence=None, at=None):
    """Reconcile one exact interrupted acquisition without age-based GC."""
    if not _hex(transaction_id):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_INVALID")
    transactions = [row for row in list_transaction_records(root)
                    if row["transaction_id"] == transaction_id]
    terminal = [row for row in transactions if row["state"] == "terminal"]
    if terminal:
        if len(terminal) != 1:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_CONFLICT")
        if (terminal_evidence is not None
                and terminal_evidence.get("evidence_digest") != terminal[0].get("evidence_digest")):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_CONFLICT")
        return terminal[0]
    prepared = [row for row in transactions if row["state"] == "prepared"]
    active = [row for row in transactions if row["state"] == "active"]
    if len(prepared) != 1 or len(active) > 1 or not prepared:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_UNCERTAIN")
    original = prepared[0]
    if terminal_evidence is None:
        terminal_evidence = session_terminal_evidence(original["session_identity"])
    if (terminal_evidence.get("state") != "verified-terminal"
            or terminal_evidence.get("session_identity") != original["session_identity"]
            or terminal_evidence.get("remaining") != 0
            or terminal_evidence.get("evidence_digest") != p.digest([
                "p4-terminal-session/v1", original["session_identity"], 0])):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SESSION_UNCERTAIN")
    rows = {row["relation_id"]: row for row in list_relations(root)}
    relations = []
    for participant in sorted(original["participants"], key=lambda value: value["participant_index"]):
        relation = rows.get(participant["relation_id"])
        if relation is None:
            continue
        if (relation["relation_type"] != "active_reference"
                or relation["state"] != "active"
                or p.digest(relation["target"]) != participant["target_digest"]
                or relation["lineage"].get("session_identity") != original["session_identity"]):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TRANSACTION_CONFLICT")
        relations.append(relation)
    release_transaction = p.digest(["p4-consumer-transaction/v1", transaction_id,
                                    "reconcile-release"])
    if relations:
        _persist_transaction(root, _transaction_body(
            release_transaction, "release", "release-prepared", original["consumer_id"],
            original["session_id"], original["session_identity"], relations,
            at=at, evidence=terminal_evidence["evidence_digest"]))
        for index, relation in enumerate(relations):
            _release_relation(
                root, relation, at=at,
                transaction={"transaction_id": release_transaction, "operation": "release",
                             "participant_count": len(relations), "participant_index": index},
                terminal_evidence=terminal_evidence)
        _persist_transaction(root, _transaction_body(
            release_transaction, "release", "released", original["consumer_id"],
            original["session_id"], original["session_identity"], relations,
            at=at, evidence=terminal_evidence["evidence_digest"]))
    terminal_body = _transaction_body(
        transaction_id, "acquire", "terminal", original["consumer_id"],
        original["session_id"], original["session_identity"], relations,
        at=at, evidence=terminal_evidence["evidence_digest"],
        participant_rows=original["participants"])
    return _persist_transaction(root, terminal_body)


def list_relations(root):
    with _registry(root, shared=True) as (_, fd):
        return _relations(fd)


def list_transaction_records(root):
    with _registry(root, create=False, shared=True) as (_, fd):
        return _transaction_records(fd)


def direct_dependencies(root, target):
    """Return durable source relationships for one exact target endpoint."""
    if isinstance(target, dict) and "producer_id" in target and "identity_kind" not in target:
        target = endpoint_for_owner(target)
    _check_endpoint(target)
    return [row for row in list_relations(root) if row["target"] == target]


def reverse_references(root, source):
    """Return the reverse projection from the durable relation records."""
    _check_endpoint(source)
    return [row for row in list_relations(root) if row["source"] == source]


def require_publication(root, owner):
    """Fail closed unless the exact owner has one durable publication relation."""
    target = endpoint_for_owner(owner)
    rows = [row for row in direct_dependencies(root, target)
            if row["relation_type"] in PUBLICATION_RELATION_TYPES
            and row["state"] == "active"]
    if len(rows) != 1:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE")
    return rows[0]


_ACCOUNTING_VIEW = ContextVar("p5_dependency_accounting_view", default=None)


@contextmanager
def accounting_scope(root, deadline):
    """Invocation-local shared read only; never used for effect admission."""
    token = _ACCOUNTING_VIEW.set({"root": Path(root), "deadline": deadline, "view": None})
    try:
        yield
    finally:
        _ACCOUNTING_VIEW.reset(token)


def _accounting_registry(root):
    context = _ACCOUNTING_VIEW.get()
    if context is None or context["root"] != Path(root):
        raise p.PolicyError("P5_ACCOUNTING_DEPENDENCY_SCOPE_INVALID")
    if context["view"] is None:
        with observation.capture(root, context["deadline"]) as trace:
            with _registry(root, create=False, shared=True) as (_, fd):
                rows = _relations(fd)
                transaction_records = _transaction_records(fd)
        context["view"] = (rows, transaction_records, trace)
    rows, transaction_records, trace = context["view"]
    observation.include(trace)
    return rows, transaction_records


def target_status(root, owner, *, accounting=False):
    """Return one coherent, fail-closed projection for an exact target."""
    target = endpoint_for_owner(owner)
    if accounting and _ACCOUNTING_VIEW.get() is not None:
        rows, transaction_records = _accounting_registry(root)
    else:
        with _registry(root, create=False, shared=True) as (_, fd):
            rows = _relations(fd)
            transaction_records = _transaction_records(fd)
    direct = [row for row in rows if row["target"] == target]
    reverse = [row for row in rows if row["source"] == target]
    projection = _reference_projection(rows, target, transaction_records)
    publications = [row for row in direct
                    if row["relation_type"] in PUBLICATION_RELATION_TYPES
                    and row["state"] == "active"]
    coverage = [row for row in direct
                if row["relation_type"] == "reference_coverage"
                and row["state"] == "active"]
    complete_coverage = False
    if (len(coverage) == 1
            and coverage[0]["lineage"].get("external_reader_closure") == "bounded-cooperative"
            and coverage[0]["lineage"].get("census_digest")):
        try:
            scope = _coverage_scope(owner)
            lineage = coverage[0]["lineage"]
            participant_digest = p.digest(scope["participants"])
            expected = p.digest(["p4-reference-coverage/v2", target,
                                 lineage["coverage_id"], participant_digest,
                                 scope["census_digest"],
                                 lineage["external_reader_closure"]])
            complete_coverage = (lineage["census_digest"] == scope["census_digest"]
                                 and lineage["participant_digest"] == participant_digest
                                 and lineage["coverage_digest"] == expected
                                 and coverage[0]["source"]["artifact_identity"] == expected)
        except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
            complete_coverage = False
    incoming = [row for row in reverse
                if row["state"] in {"active", "retained", "interrupted"}]
    unresolved = (bool(projection["incomplete_transactions"])
                  or bool(projection["conflicting"])
                  or any(row["state"] == "interrupted" for row in direct)
                  or len(publications) != 1
                  or len(coverage) != 1)
    reference_complete = bool(publications) and complete_coverage and not unresolved
    snapshot = {
        "target": target,
        "relations": direct,
        "direct_dependencies": direct,
        "reverse_references": reverse,
        "active_references": projection["active"],
        "retained_references": projection["retained"],
        "incoming_references": incoming,
        "unresolved_transactions": projection["incomplete_transactions"],
        "conflicting_references": projection["conflicting"],
        "publication_complete": len(publications) == 1,
        "dependency_complete": len(publications) == 1 and not bool(projection["conflicting"]),
        "coverage_complete": complete_coverage,
        "reference_complete": reference_complete,
        "mutation_blocked": (not reference_complete or bool(projection["active"])
                              or bool(projection["retained"]) or bool(incoming)
                              or bool(projection["conflicting"])),
        "execution_authorization": False,
    }
    snapshot["snapshot_digest"] = p.digest(snapshot)
    return snapshot


def record_reference_coverage(root, owner, coverage_id, participants, *, at=None,
                              external_reader_closure="bounded-cooperative"):
    """Record an explicit bounded access model required for completeness.

    This is separate from publication and from lifecycle authorization.  A
    caller must name every cooperative participant and explicitly attest to a
    bounded reader boundary; absent this relation the target remains
    protected even when it has a valid publication.
    """
    target = endpoint_for_owner(owner)
    if (not isinstance(coverage_id, str) or not _run(coverage_id)
            or not isinstance(participants, (list, tuple)) or not participants
            or len(participants) > MAX_SCOPE
            or len(set(participants)) != len(participants)
            or any(not isinstance(value, str) or not re.fullmatch(
                r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", value) for value in participants)
            or external_reader_closure != "bounded-cooperative"):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_COVERAGE_INVALID")
    publication = [row for row in direct_dependencies(root, target)
                   if row["relation_type"] in PUBLICATION_RELATION_TYPES
                   and row["state"] == "active"]
    if len(publication) != 1:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE")
    scope = _coverage_scope(owner)
    if sorted(participants) != scope["participants"]:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_COVERAGE_SCOPE_MISMATCH")
    participant_digest = p.digest(scope["participants"])
    coverage_digest = p.digest(["p4-reference-coverage/v2", target, coverage_id,
                                participant_digest, scope["census_digest"],
                                external_reader_closure])
    source = _endpoint(
        identity_kind="reference-boundary", producer_id="p4-reference-authority",
        run_id=coverage_id, artifact_class="reference-coverage",
        profile_id="p4-consumer-census/v1", workspace=target["workspace"],
        root_identity=None, artifact_identity=coverage_digest)
    if at is None:
        at = owner.get("completed_at") or owner.get("created_at")
    if not isinstance(at, str):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TIME_INVALID")
    lineage = {"coverage_id": coverage_id, "coverage_digest": coverage_digest,
               "participant_digest": participant_digest,
               "census_digest": scope["census_digest"],
               "external_reader_closure": external_reader_closure,
               "plan_id": None, "receipt_id": None}
    relation = _relation(source, target, relation_type="reference_coverage",
                         state="active", at=at, lineage=lineage)
    _persist_relations(root, [relation])
    return relation


def record_source_reference_coverage(root, owner, coverage_id, *, at=None):
    """Record exactly one coverage relation from the checked-in census.

    Actual qualification adapters use this narrow entry point so participant
    lists cannot be supplied by the producer or by a caller. An already valid
    coverage relation is reused; conflicting or duplicate coverage remains
    protective.
    """
    target = endpoint_for_owner(owner)
    existing = [row for row in direct_dependencies(root, target)
                if row["relation_type"] == "reference_coverage"
                and row["state"] == "active"]
    if existing:
        if len(existing) != 1:
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_COVERAGE_CONFLICT")
        scope = _coverage_scope(owner)
        lineage = existing[0]["lineage"]
        expected = p.digest(["p4-reference-coverage/v2", target,
                             lineage.get("coverage_id"),
                             p.digest(scope["participants"]),
                             scope["census_digest"],
                             "bounded-cooperative"])
        if (lineage.get("census_digest") != scope["census_digest"]
                or lineage.get("participant_digest") != p.digest(scope["participants"])
                or lineage.get("coverage_digest") != expected
                or existing[0]["source"]["artifact_identity"] != expected):
            raise p.PolicyError("P4_REFERENCE_DEPENDENCY_COVERAGE_CONFLICT")
        return existing[0]
    scope = _coverage_scope(owner)
    return record_reference_coverage(root, owner, coverage_id,
                                     scope["participants"], at=at)
