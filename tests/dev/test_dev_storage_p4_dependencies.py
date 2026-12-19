"""Durable cross-producer dependency and reverse-reference regressions."""
from pathlib import Path
import json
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


def test_dependency_registry_allows_shared_namespace_parents(tmp_path):
    value = owner()
    dot = tmp_path / ".pocketlab-dev"
    dot.mkdir(mode=0o755)
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    registry = tmp_path / dependencies.REGISTRY
    assert registry.stat().st_mode & 0o077 == 0
    assert dependencies.require_publication(tmp_path, value)["target"] == dependencies.endpoint_for_owner(value)


def test_package_owner_record_can_bind_from_its_registered_artifact_class():
    value = {key: item for key, item in owner().items() if key != "profile"}
    endpoint = dependencies.endpoint_for_owner(value)
    assert endpoint["profile_id"] == "p4-managed-compressed-package/v1"
    assert endpoint["artifact_class"] == "developer-source-package"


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


def test_consumer_scope_allocates_independent_instances_and_exact_release(tmp_path):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    with dependencies.consumer_scope(tmp_path, [value], "shared-reader") as outer:
        with dependencies.consumer_scope(tmp_path, [value], "shared-reader") as inner:
            assert outer[0]["source"]["run_id"] != inner[0]["source"]["run_id"]
            assert len(dependencies.active_references(tmp_path, value)) == 2
        assert dependencies.active_references(tmp_path, value) == outer
    assert dependencies.active_references(tmp_path, value) == []


def test_multi_artifact_consumer_scope_releases_as_one_durable_transaction(tmp_path):
    first = owner()
    second = {**owner(), "run_id": "2" * 32, "root_identity": "d" * 64}
    for value in (first, second):
        dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    with dependencies.consumer_scope(tmp_path, [first, second], "reader") as held:
        assert len(held) == 2
        assert len(dependencies.active_references(tmp_path, first)) == 1
        assert len(dependencies.active_references(tmp_path, second)) == 1
    assert dependencies.active_references(tmp_path, first) == []
    assert dependencies.active_references(tmp_path, second) == []


def test_release_requires_the_exact_durable_acquisition(tmp_path):
    value = owner()
    active = dependencies.record_consumer_reference(
        tmp_path, value, "reader", "f" * 64, at="2026-12-07T10:00:00Z")
    forged = {**active, "relation_id": "0" * 64}
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_CHANGED"):
        dependencies.release_consumer_reference(tmp_path, forged,
                                                at="2026-12-07T10:00:01Z")
    assert dependencies.active_references(tmp_path, value) == [active]
    released = dependencies.release_consumer_reference(
        tmp_path, active, at="2026-12-07T10:00:01Z")
    assert dependencies.release_consumer_reference(tmp_path, active) == released
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_CONFLICT"):
        dependencies.record_consumer_reference(
            tmp_path, value, "reader", "f" * 64, at="2026-12-07T10:00:02Z")


def test_transaction_operation_and_state_must_match(tmp_path):
    value = owner()
    active = dependencies.record_consumer_reference(
        tmp_path, value, "reader", "f" * 64, at="2026-12-07T10:00:00Z")
    invalid = dependencies._relation(
        active["source"], active["target"], relation_type="active_reference",
        state="released", at="2026-12-07T10:00:01Z",
        lineage={"acquisition_id": active["lineage"]["acquisition_id"],
                 "plan_id": active["lineage"]["plan_id"], "receipt_id": None},
        transaction={"transaction_id": "e" * 64, "operation": "acquire",
                     "participant_count": 1, "participant_index": 0})
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_TRANSACTION_INVALID"):
        dependencies.record_relation(tmp_path, invalid)


def test_partial_multi_artifact_transaction_remains_protective(tmp_path):
    first, second = owner(), {**owner(), "run_id": "2" * 32, "root_identity": "d" * 64}
    active = dependencies.record_consumer_reference(
        tmp_path, first, "reader", "f" * 64,
        _transaction={"transaction_id": "e" * 64, "operation": "acquire",
                      "participant_count": 2, "participant_index": 0},
        at="2026-12-07T10:00:00Z")
    status = dependencies.target_status(tmp_path, first)
    assert status["active_references"] == [active]
    assert status["unresolved_transactions"] == ["e" * 64]
    assert status["reference_complete"] is False
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE"):
        dependencies.record_reference_coverage(tmp_path, first, "scope-1", ["reader"])
    assert second["run_id"] != first["run_id"]


def test_bounded_coverage_establishes_completeness_without_authorizing_execution(tmp_path):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    before = dependencies.target_status(tmp_path, value)
    assert before["reference_complete"] is False
    dependencies.record_reference_coverage(
        tmp_path, value, "scope-1",
        ["p4-real-case-preservation", "p4-real-case-readback"])
    status = dependencies.target_status(tmp_path, value)
    assert status["reference_complete"] is True
    assert status["execution_authorization"] is False
    assert status["snapshot_digest"] == p.digest({key: value for key, value in status.items()
                                                    if key != "snapshot_digest"})


def test_tampered_relation_content_with_original_filename_fails_closed(tmp_path):
    value = owner()
    relation_id = dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    relation_path = tmp_path / dependencies.REGISTRY / (relation_id + ".json")
    body = json.loads(relation_path.read_text())
    body["source"]["artifact_identity"] = "e" * 64
    relation_path.write_text(json.dumps(body))
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_CHANGED"):
        dependencies.list_relations(tmp_path)


def test_registry_capacity_rejects_new_records_without_dropping_existing_state(tmp_path,
                                                                                 monkeypatch):
    value = owner()
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    monkeypatch.setattr(dependencies, "MAX_RELATIONS", 1)
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_LIMIT"):
        dependencies.record_consumer_reference(tmp_path, value, "reader", "f" * 64)
    assert len(dependencies.list_relations(tmp_path)) == 1


def test_source_derived_census_covers_all_eight_actual_lanes():
    import dev_storage_consumer_census as census
    contract = json.loads((ROOT / census.CONTRACT).read_text())
    p.validate_schema("p4-consumer-census", contract)
    assert census.validate_source_paths(ROOT)
    rows = census.entries()
    assert [row["case_id"] for row in rows] == [f"Q4-00{index}" for index in range(1, 9)]
    assert {row["producer_id"] for row in rows} == {
        "pocketlab-lite.docs-playwright", "browser-tests", "security-assurance",
        "source-packaging", "developer-tool-cache", "qualification-controller",
        "coordinated-runtime",
    }
    assert contract["consumers"] == rows
    assert all(row["disposition"] == "integrated-bounded-readback" for row in rows)


def test_p3_admission_consumes_dependency_facts_without_authorizing_execution(tmp_path):
    from dev_storage_execution import Manager
    value = owner()
    manager = Manager(tmp_path, producer_id="source-packaging",
                      artifact_class="developer-source-package")
    dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    assert manager._dependency_reasons(value) == [
        "P4_REFERENCE_DEPENDENCY_CLOSURE_INCOMPLETE",
        "P4_REFERENCE_DEPENDENCY_MUTATION_BLOCKED",
    ]
    dependencies.record_reference_coverage(
        tmp_path, value, "scope-1",
        ["p4-real-case-preservation", "p4-real-case-readback"])
    assert manager._dependency_reasons(value) == []
    active = dependencies.record_consumer_reference(tmp_path, value, "reader", "f" * 64)
    assert active["execution_authorization"] is False
    assert manager._dependency_reasons(value) == ["P4_REFERENCE_DEPENDENCY_MUTATION_BLOCKED"]


@pytest.mark.parametrize("change", [
    {"producer_id": "browser-tests"},
    {"profile": "p4-generated-tree/v1"},
    {"artifact_class": "deterministic-completion-summary"},
    {"producer_id": "p3-qualification-fixture"},
    {"producer_id": "production-release"},
])
def test_r01_dependency_endpoint_rejects_cross_producer_class_profile(tmp_path, change):
    value = {**owner(), **change}
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_OWNER_INVALID"):
        dependencies.record_publication(tmp_path, value, "d" * 64, "tracked-source")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("producer,artifact_class,profile", [
    ("pocketlab-lite.docs-playwright", "deterministic-completion-summary", "p4-small-completion-summary/v1"),
    ("pocketlab-lite.docs-playwright", "sanitized-test-report-tree", "p4-generated-tree/v1"),
    ("browser-tests", "deterministic-completion-summary", "p4-small-completion-summary/v1"),
    ("browser-tests", "sanitized-test-report-tree", "p4-generated-tree/v1"),
    ("qualification-controller", "controller-cleanup-summary", "p4-small-completion-summary/v1"),
    ("coordinated-runtime", "runtime-cleanup-summary", "p4-small-completion-summary/v1"),
    ("security-assurance", "sanitized-validation-summary", "p4-small-completion-summary/v1"),
    ("source-packaging", "developer-source-package", "p4-managed-compressed-package/v1"),
    ("developer-tool-cache", "managed-cache-generation-payload", "p4-managed-cache-payload/v1"),
])
def test_r01_registered_endpoint_and_shared_view_profile_binding(producer, artifact_class, profile):
    """Synthetic identity matrix; not a producer or qualification fixture."""
    import dev_storage_profiles as profiles
    import dev_storage_references as references

    value = {**owner(), "producer_id": producer,
             "artifact_class": artifact_class, "profile": profile}
    assert profiles.profile_for_class(producer, artifact_class) == profile
    assert dependencies.endpoint_for_owner(value)["profile_id"] == profile
    view = references.shared_view(value, artifact_class, profile_reference_digest="e" * 64, holds={})
    assert view["body"]["execution_authorization"] is False
    wrong = profiles.TREE if profile != profiles.TREE else profiles.SMALL
    changed = {**value, "profile": wrong}
    with pytest.raises(p.PolicyError, match="P4_REFERENCE_DEPENDENCY_OWNER_INVALID"):
        dependencies.endpoint_for_owner(changed)
    with pytest.raises(p.PolicyError, match="P4_SHARED_REFERENCE_SCOPE_UNSUPPORTED"):
        references.shared_view(changed, artifact_class, profile_reference_digest="e" * 64, holds={})
