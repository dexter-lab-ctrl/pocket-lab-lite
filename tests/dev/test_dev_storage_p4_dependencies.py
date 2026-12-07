"""Durable cross-producer dependency and reverse-reference regressions."""
from pathlib import Path
import os
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_dependency_authority as dependencies
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, relative_dir
from dev_storage_receipts import atomic_record


def owner():
    return {
        "producer_id": "source-packaging",
        "run_id": "a" * 32,
        "artifact_class": "developer-source-package",
        "profile": "p4-managed-compressed-package/v1",
        "workspace": "b" * 64,
        "root_identity": "c" * 64,
        "created_at": "2026-12-07T10:00:00Z",
    }


def test_publication_relationship_survives_reopen_and_has_reverse_projection(tmp_path):
    value = owner()
    source = "d" * 64
    relation_id = dependencies.record_publication(
        tmp_path, value, source, "tracked-source-package-input",
        source_producer="git-source", source_run="e" * 40,
        source_artifact_class="tracked-source", source_profile="p4-source/v1")

    rows = dependencies.list_relations(tmp_path)
    assert [row["relation_id"] for row in rows] == [relation_id]
    target = dependencies.endpoint_for_owner(value)
    assert dependencies.direct_dependencies(tmp_path, target) == rows
    source_endpoint = rows[0]["source"]
    assert dependencies.reverse_references(tmp_path, source_endpoint) == rows
    assert dependencies.require_publication(tmp_path, value)["relation_id"] == relation_id
    assert dependencies.target_status(tmp_path, value)["reference_complete"] is False


def test_publication_is_idempotent_only_for_the_exact_relation(tmp_path):
    value = owner()
    kwargs = {
        "source_producer": "git-source", "source_run": "e" * 40,
        "source_artifact_class": "tracked-source",
        "source_profile": "p4-source/v1",
    }
    first = dependencies.record_publication(tmp_path, value, "d" * 64,
                                             "tracked-source", **kwargs)
    assert dependencies.record_publication(tmp_path, value, "d" * 64,
                                           "tracked-source", **kwargs) == first
    assert len(dependencies.list_relations(tmp_path)) == 1
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE"):
        dependencies.require_publication(tmp_path, {**value, "root_identity": "f" * 64})


def test_unknown_or_partial_registry_members_fail_closed(tmp_path):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    with absolute_dir(tmp_path) as root:
        with relative_dir(root, dependencies.REGISTRY) as fd:
            descriptor = os.open(".partial-unfinished", os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                                 0o600, dir_fd=fd)
            os.close(descriptor)
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_UNCERTAIN"):
        dependencies.list_relations(tmp_path)


def test_active_consumer_reference_has_durable_release_and_stale_protection(tmp_path):
    value = owner()
    session = "f" * 64
    active = dependencies.record_consumer_reference(
        tmp_path, value, "qualification-readback", session,
        at="2026-12-07T10:00:00Z")
    assert dependencies.active_references(tmp_path, value) == [active]

    released = dependencies.release_consumer_reference(
        tmp_path, active, at="2026-12-07T10:00:01Z")
    assert released["state"] == "released"
    assert dependencies.active_references(tmp_path, value) == []
    assert dependencies.target_status(tmp_path, value)["active_references"] == []

    stale = dependencies.record_consumer_reference(
        tmp_path, value, "crashed-reader", "1" * 64,
        at="2026-12-07T10:00:02Z")
    assert dependencies.active_references(tmp_path, value) == [stale]


def test_replacement_lineage_is_exact_owner_to_owner_relation(tmp_path):
    old = owner()
    replacement = {**old, "run_id": "2" * 32, "root_identity": "d" * 64}
    relation = dependencies.record_link(
        tmp_path, old, replacement, "replacement_lineage",
        at="2026-12-07T10:00:00Z", plan_id="e" * 64)
    assert relation in {row["relation_id"] for row in dependencies.list_relations(tmp_path)}
    assert dependencies.direct_dependencies(
        tmp_path, dependencies.endpoint_for_owner(replacement)) == [
            row for row in dependencies.list_relations(tmp_path)
            if row["relation_id"] == relation]
