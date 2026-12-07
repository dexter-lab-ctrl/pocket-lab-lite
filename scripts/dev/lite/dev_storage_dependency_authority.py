"""Durable cross-producer dependency and reverse-reference authority.

This registry records authenticated producer publication relationships. It is
not a lifecycle executor and it never grants an operation. Records are
immutable, descriptor-relative and retained when a publication is interrupted;
unknown records, partial records and ambiguous endpoints fail closed.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
import re
import secrets
from pathlib import Path

import dev_storage_policy as p
import dev_storage_profiles as profiles
from dev_storage_fs import absolute_dir, identity, relative_dir, require_private
from dev_storage_receipts import atomic_record, lock, record

SCHEMA = "p4-reference-dependency"
VERSION = "pocketlab-lite.p4-reference-dependency/v1"
REGISTRY = ".pocketlab-dev/p4-reference-dependencies"
MAX_RELATIONS = 4096
MAX_RECORD = 64 * 1024
RELATION_TYPES = frozenset({
    "publication_dependency", "active_reference", "retained_reference",
    "component_ownership", "installed_tool_dependency", "executable_dependency",
    "environment_dependency", "promotion_dependency", "audit_dependency",
    "recovery_dependency", "replacement_lineage", "interrupted_publication",
    "reference_coverage",
})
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
        if endpoint["root_identity"] is None:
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
    required = (owner.get("producer_id"), owner.get("run_id"), artifact_class,
                profile, owner.get("workspace"), owner.get("root_identity"))
    if (not all(isinstance(value, str) and value for value in required)
            or not _hex(owner["workspace"]) or not _hex(owner["root_identity"])
            or not _run(owner["run_id"])):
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
                "participant_digest", "external_reader_closure"):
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
        if (acquisition_id is not None
                and acquisition_id != p.digest([
                    "p4-consumer-acquisition/v1", row["source"], row["target"],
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
        registry_context = relative_dir(repo, REGISTRY, create=create, private=True)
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
            if len(rows) >= MAX_RELATIONS:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_LIMIT")
            if not re.fullmatch(r"[a-f0-9]{64}\.json", entry.name) or not entry.is_file(follow_symlinks=False):
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_UNCERTAIN")
            value = record(fd, entry.name, SCHEMA, limit=MAX_RECORD)
            if value["relation_id"] != entry.name[:-5]:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
            rows.append(_check_relation(value))
    return sorted(rows, key=lambda value: value["relation_id"])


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
                                 transaction=None):
    target = endpoint_for_owner(owner)
    source = _consumer_source(owner, consumer_id, session_id)
    if at is None:
        from dev_storage_planning import now_utc
        at = now_utc()
    acquisition_id = acquisition_id or p.digest([
        "p4-consumer-acquisition/v1", source, target, consumer_id, session_id])
    if not _hex(acquisition_id):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ACQUISITION_INVALID")
    lineage = {"acquisition_id": acquisition_id,
               "plan_id": plan_id or p.digest([consumer_id, session_id]),
               "receipt_id": None}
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
                              plan_id=None, acquisition_id=None, _transaction=None):
    """Record an exact active reader session; stale active rows remain protective."""
    relation = _consumer_reference_relation(
        owner, consumer_id, session_id, at=at, plan_id=plan_id,
        acquisition_id=acquisition_id, transaction=_transaction)
    _check_acquisition_reuse(root, [relation])
    _persist_relations(root, [relation])
    return relation


def _release_relation(root, relation, *, at=None, transaction=None):
    """Publish a terminal release; an unreleased active row remains fail-closed."""
    if (not isinstance(relation, dict) or relation.get("relation_type") != "active_reference"
            or relation.get("state") != "active"):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_INVALID")
    _check_relation(relation)
    if at is None:
        from dev_storage_planning import now_utc
        at = now_utc()
    acquisition_id = relation["lineage"].get("acquisition_id") or relation["relation_id"]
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
    released = _relation(relation["source"], relation["target"],
                         relation_type="active_reference", state="released", at=at,
                         lineage={"acquisition_id": acquisition_id},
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


def _reference_projection(rows, target):
    relevant = [row for row in rows if row["target"] == target]
    # Transactions may span several exact artifacts. Resolve their state
    # from the one durable registry snapshot, not from a target-local slice;
    # otherwise a valid multi-artifact release would remain permanently
    # unresolved on every individual target.
    incomplete_transactions, operations = _transaction_groups(rows)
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
    return {
        "active": [row for key, row in active_by_key.items() if key not in released_keys],
        "retained": [row for row in relevant
                      if row["state"] == "retained" and row["relation_type"] != "reference_coverage"],
        "incomplete_transactions": sorted(incomplete_transactions),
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
    # A consumer identity names the role, not an acquisition instance.  The
    # nonce prevents a released session from colliding with a later session
    # that reads the same generation set.
    session_id = p.digest(["p4-consumer-session/v1", consumer_id,
                           sorted(unique), secrets.token_hex(32)])
    transaction_id = p.digest(["p4-consumer-transaction/v1", session_id,
                               "acquire", secrets.token_hex(32)])
    relations = []
    try:
        participant_count = len(unique)
        relations = [_consumer_reference_relation(
            unique[artifact_identity], consumer_id, session_id, at=at,
            plan_id=p.digest([consumer_id, session_id, artifact_identity]),
            transaction={"transaction_id": transaction_id, "operation": "acquire",
                         "participant_count": participant_count,
                         "participant_index": index})
            for index, artifact_identity in enumerate(sorted(unique))]
        _check_acquisition_reuse(root, relations)
        _persist_relations(root, relations)
        yield relations
    finally:
        if relations:
            release_transaction = p.digest(["p4-consumer-transaction/v1", session_id,
                                            "release", secrets.token_hex(32)])
            for index, relation in enumerate(reversed(relations)):
                _release_relation(
                    root, relation, at=at,
                    transaction={"transaction_id": release_transaction, "operation": "release",
                                 "participant_count": len(relations),
                                 "participant_index": index})


def list_relations(root):
    with _registry(root, shared=True) as (_, fd):
        return _relations(fd)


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
            if row["relation_type"] == "publication_dependency" and row["state"] == "active"]
    if len(rows) != 1:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE")
    return rows[0]


def target_status(root, owner):
    """Return one coherent, fail-closed projection for an exact target."""
    target = endpoint_for_owner(owner)
    with _registry(root, create=False, shared=True) as (_, fd):
        rows = _relations(fd)
    direct = [row for row in rows if row["target"] == target]
    reverse = [row for row in rows if row["source"] == target]
    projection = _reference_projection(rows, target)
    publications = [row for row in direct
                    if row["relation_type"] == "publication_dependency"
                    and row["state"] == "active"]
    coverage = [row for row in direct
                if row["relation_type"] == "reference_coverage"
                and row["state"] == "active"]
    complete_coverage = (len(coverage) == 1
                         and coverage[0]["lineage"].get("external_reader_closure")
                         == "bounded-cooperative")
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
    participant_digest = p.digest(sorted(participants))
    coverage_digest = p.digest(["p4-reference-coverage/v1", target, coverage_id,
                                participant_digest, external_reader_closure])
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
               "external_reader_closure": external_reader_closure,
               "plan_id": None, "receipt_id": None}
    relation = _relation(source, target, relation_type="reference_coverage",
                         state="active", at=at, lineage=lineage)
    publication = [row for row in direct_dependencies(root, target)
                   if row["relation_type"] == "publication_dependency"
                   and row["state"] == "active"]
    if len(publication) != 1:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE")
    _persist_relations(root, [relation])
    return relation
