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
})
STATES = frozenset({"active", "retained", "released", "interrupted"})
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
              plan_id=None, receipt_id=None):
    if relation_type not in RELATION_TYPES or state not in STATES:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SCOPE_INVALID")
    if target["root_identity"] is None:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_TARGET_UNBOUND")
    lineage_digest = p.digest({"source": source, "target": target,
                               "relation_type": relation_type,
                               "state": state, "lineage": lineage})
    body = {"schema_version": VERSION, "relation_id": "0" * 64,
            "relation_type": relation_type, "state": state,
            "source": source, "target": target,
            "lineage": {"lineage_digest": lineage_digest,
                        "plan_id": plan_id, "receipt_id": receipt_id},
            "created_at": p.utc(at), "execution_authorization": False}
    body["relation_id"] = p.digest({key: value for key, value in body.items()
                                     if key != "relation_id"})
    p.validate_schema(SCHEMA, body)
    return body


@contextmanager
def _registry(root, *, create=False, shared=False):
    root = Path(root)
    if not root.is_absolute() or root == Path("/"):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ROOT_INVALID")
    with absolute_dir(root) as repo:
        try:
            with relative_dir(repo, REGISTRY, create=create, private=True) as fd:
                require_private(fd)
                with lock(fd, shared=shared):
                    yield repo, fd
        except FileNotFoundError:
            if create:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_ROOT_INVALID")
            yield None, None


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
            rows.append(value)
    return sorted(rows, key=lambda value: value["relation_id"])


def record_relation(root, relation):
    """Persist one immutable relationship; callers hold their producer locks."""
    p.validate_schema(SCHEMA, relation)
    if relation["relation_id"] != p.digest({key: value for key, value in relation.items()
                                            if key != "relation_id"}):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
    with _registry(root, create=True) as (_, fd):
        name = relation["relation_id"] + ".json"
        try:
            existing = record(fd, name, SCHEMA, limit=MAX_RECORD)
        except FileNotFoundError:
            atomic_record(fd, name, relation, schema=SCHEMA, limit=MAX_RECORD)
        else:
            if existing != relation:
                raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CONFLICT")
    return relation["relation_id"]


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


def record_consumer_reference(root, owner, consumer_id, session_id, *, at=None,
                              plan_id=None):
    """Record an exact active reader session; stale active rows remain protective."""
    target = endpoint_for_owner(owner)
    source = _consumer_source(owner, consumer_id, session_id)
    if at is None:
        from dev_storage_planning import now_utc
        at = now_utc()
    lineage = {"lineage_digest": p.digest([source, target, consumer_id, session_id]),
               "plan_id": plan_id or p.digest([consumer_id, session_id]),
               "receipt_id": None}
    relation = _relation(source, target, relation_type="active_reference", state="active",
                         at=at, lineage=lineage, plan_id=lineage["plan_id"])
    record_relation(root, relation)
    return relation


def release_consumer_reference(root, relation, *, at=None):
    """Publish a terminal release; an unreleased active row remains fail-closed."""
    if (not isinstance(relation, dict) or relation.get("relation_type") != "active_reference"
            or relation.get("state") != "active"):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_RELEASE_INVALID")
    if at is None:
        from dev_storage_planning import now_utc
        at = now_utc()
    released = _relation(relation["source"], relation["target"],
                         relation_type="active_reference", state="released", at=at,
                         lineage=relation["lineage"],
                         plan_id=relation["lineage"]["plan_id"],
                         receipt_id=relation["lineage"]["receipt_id"])
    record_relation(root, released)
    return released


def _reference_key(row):
    lineage = row["lineage"]
    return (p.digest(row["source"]), p.digest(row["target"]), row["relation_type"],
            lineage["plan_id"], lineage["receipt_id"])


def active_references(root, target=None):
    """Return active sessions without a matching durable release record."""
    rows = list_relations(root)
    released = {_reference_key(row) for row in rows
                if row["relation_type"] == "active_reference" and row["state"] == "released"}
    result = [row for row in rows
              if row["relation_type"] == "active_reference" and row["state"] == "active"
              and _reference_key(row) not in released]
    if target is not None:
        if isinstance(target, dict) and "producer_id" in target and "identity_kind" not in target:
            target = endpoint_for_owner(target)
        result = [row for row in result if row["target"] == target]
    return result


@contextmanager
def consumer_scope(root, owners, consumer_id, *, at=None):
    """Hold durable active-reference lineage for the caller's read window."""
    if not isinstance(owners, (list, tuple)) or not owners or len(owners) > 64:
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_SCOPE_INVALID")
    unique = {}
    for owner in owners:
        target = endpoint_for_owner(owner)
        unique[target["artifact_identity"]] = owner
    session_id = p.digest([consumer_id, sorted(unique)])
    relations = []
    try:
        for artifact_identity in sorted(unique):
            relations.append(record_consumer_reference(
                root, unique[artifact_identity], consumer_id, session_id, at=at,
                plan_id=p.digest([consumer_id, session_id, artifact_identity])))
        yield relations
    finally:
        for relation in reversed(relations):
            release_consumer_reference(root, relation, at=at)


def list_relations(root):
    with _registry(root, shared=True) as (_, fd):
        return _relations(fd)


def direct_dependencies(root, target):
    """Return durable source relationships for one exact target endpoint."""
    p.validate_schema(SCHEMA, {"schema_version": VERSION, "relation_id": "0" * 64,
                               "relation_type": "publication_dependency", "state": "active",
                               "source": target, "target": target,
                               "lineage": {"lineage_digest": "0" * 64, "plan_id": None, "receipt_id": None},
                               "created_at": "2026-01-01T00:00:00Z", "execution_authorization": False})
    return [row for row in list_relations(root) if row["target"] == target]


def reverse_references(root, source):
    """Return the reverse projection from the durable relation records."""
    p.validate_schema(SCHEMA, {"schema_version": VERSION, "relation_id": "0" * 64,
                               "relation_type": "publication_dependency", "state": "active",
                               "source": source, "target": source,
                               "lineage": {"lineage_digest": "0" * 64, "plan_id": None, "receipt_id": None},
                               "created_at": "2026-01-01T00:00:00Z", "execution_authorization": False})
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
    target = endpoint_for_owner(owner)
    rows = direct_dependencies(root, target)
    if any(row["target"] != target for row in rows):
        raise p.PolicyError("P4_REFERENCE_DEPENDENCY_CHANGED")
    return {"target": target, "relations": rows,
            "active_references": active_references(root, target),
            "publication_complete": sum(row["relation_type"] == "publication_dependency"
                                         and row["state"] == "active" for row in rows) == 1,
            "reference_complete": False, "execution_authorization": False}
