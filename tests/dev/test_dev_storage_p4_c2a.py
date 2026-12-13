"""C2-A qualification-context, effect-attribution and preservation regressions."""

from copy import deepcopy
from pathlib import Path

import pytest

from p3_storage_fixture import create_workspace
import dev_storage_lifecycle_effects as effects
import dev_storage_policy as p
import dev_storage_qualification_authority as qualification
import dev_storage_summary_authority as summary
from dev_storage_real_lifecycle_case import (initialize_case_lifecycle_domain,
                                              preservation_envelope)


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    return create_workspace(tmp_path, monkeypatch)


def _context(tmp_path, *, action="archive", root_name="pocketlab-p4-qualification-c2a"):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    root = tmp_path / root_name
    root.mkdir(mode=0o700)
    return root, qualification.issue(
        Ed25519PrivateKey.generate(), root=root,
        qualification_run_id="a" * 32, case_id="Q8-004",
        source_head="b" * 40, source_tree="c" * 40,
        branch="feat/dev-storage-p4-producer-integration",
        contracts_digest="d" * 64,
        producer_id="source-packaging",
        artifact_class="developer-source-package",
        profile_id="p4-managed-compressed-package/v1", action=action,
        producer_run_id="e" * 32, artifact_generation="e" * 32)


def test_qualification_context_is_signed_exact_and_consumable_once(tmp_path):
    root, context = _context(tmp_path)
    body = qualification.verify(context, root=root,
                                expected={"producer_id": "source-packaging",
                                          "action": "archive"})
    assert body["production_activation"] is False
    assert body["execution_authorization"] is False
    with qualification.scope(context, root):
        assert qualification.admit(
            root, producer_id="source-packaging",
            artifact_class="developer-source-package", action="archive",
            producer_run_id="e" * 32,
            profile_id="p4-managed-compressed-package/v1") == body["context_id"]
        assert qualification.current_body()["case_id"] == "Q8-004"
        qualification.consume()
    with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CONTEXT_REPLAYED"):
        with qualification.scope(context, root):
            pass


def test_qualification_context_can_bind_reviewed_accounting_authority(tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    import hashlib

    authority_key = Ed25519PrivateKey.generate()
    public = authority_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    authority = {
        "authority_id": "dedicated-dev-physical-authority",
        "authority_type": "physical_backing",
        "key_id": hashlib.sha256(bytes.fromhex(public)).hexdigest(),
        "public_key": public,
        "boundary_identity": "f" * 64,
    }
    root, context = _context(tmp_path)
    context = qualification.issue(
        Ed25519PrivateKey.generate(), root=root,
        qualification_run_id="a" * 32, case_id="Q8-004",
        source_head="b" * 40, source_tree="c" * 40,
        branch="feat/dev-storage-p4-producer-integration",
        contracts_digest="d" * 64,
        producer_id="source-packaging", artifact_class="developer-source-package",
        profile_id="p4-managed-compressed-package/v1", action="archive",
        producer_run_id="e" * 32, artifact_generation="e" * 32,
        accounting_authority=authority)
    assert qualification.verify(context, root=root)["accounting_authority"] == authority


@pytest.mark.parametrize("field,value", [
    ("action", "retire"),
    ("producer_id", "browser-tests"),
    ("artifact_class", "managed-cache-generation-payload"),
    ("profile_id", "p4-small-completion-summary/v1"),
    ("producer_run_id", "f" * 32),
])
def test_qualification_context_rejects_scope_substitution(tmp_path, field, value):
    root, context = _context(tmp_path)
    with qualification.scope(context, root):
        expected = {
            "producer_id": "source-packaging",
            "artifact_class": "developer-source-package",
            "action": "archive",
            "producer_run_id": "e" * 32,
            "profile_id": "p4-managed-compressed-package/v1",
        }
        expected[field] = value
        with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CONTEXT_BINDING_INVALID"):
            qualification.admit(root, **expected)


def test_tree_profile_resolves_shared_summary_plan_artifact_class(tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    root = tmp_path / "pocketlab-p4-qualification-tree-plan"
    root.mkdir(mode=0o700)
    context = qualification.issue(
        Ed25519PrivateKey.generate(), root=root,
        qualification_run_id="a" * 32, case_id="Q8-006",
        source_head="b" * 40, source_tree="c" * 40,
        branch="feat/dev-storage-p4-producer-integration",
        contracts_digest="d" * 64,
        producer_id="pocketlab-lite.docs-playwright",
        artifact_class="sanitized-test-report-tree",
        profile_id="p4-generated-tree/v1", action="archive",
        producer_run_id="e" * 32, artifact_generation="e" * 32)
    plan = {
        "action": "archive",
        "artifact_id": "f" * 64,
        "plan_id": "1" * 64,
        "producer_id": "pocketlab-lite.docs-playwright",
        "producer_run_id": "e" * 32,
        "details": {"authority": {},
                    "profile": {"profile_id": "p4-generated-tree/v1"}},
        "destination": {"identity": "2" * 64},
    }
    with qualification.scope(context, root, expected={
            "producer_id": "pocketlab-lite.docs-playwright",
            "artifact_class": "sanitized-test-report-tree",
            "profile_id": "p4-generated-tree/v1", "action": "archive",
            "producer_run_id": "e" * 32}):
        assert qualification.bind_plan(plan) == context["body"]["context_id"]


def test_qualification_recovery_retains_original_authority_identity(tmp_path):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    root = tmp_path / "pocketlab-p4-qualification-recovery-identity"
    root.mkdir(mode=0o700)
    producer = "pocketlab-lite.docs-playwright"
    artifact_class = "deterministic-completion-summary"
    profile = "p4-small-completion-summary/v1"
    run = "e" * 32
    original_activation = "f" * 64
    context = qualification.issue(
        Ed25519PrivateKey.generate(), root=root,
        qualification_run_id="a" * 32, case_id="Q9-002",
        source_head="b" * 40, source_tree="c" * 40,
        branch="feat/dev-storage-p4-producer-integration",
        contracts_digest="d" * 64, producer_id=producer,
        artifact_class=artifact_class, profile_id=profile, action="recover",
        producer_run_id=run, artifact_generation=run)
    token = summary._RECOVERY.set(
        (producer, run, "1" * 64, original_activation,
         "2026-12-09T00:00:00Z", "archive", artifact_class))
    try:
        with qualification.scope(context, root, expected={
                "producer_id": producer, "artifact_class": artifact_class,
                "action": "recover", "producer_run_id": run,
                "profile_id": profile}):
            authority = summary.SummaryAuthority(root, producer)
            assert authority.admit(None) == original_activation
    finally:
        summary._RECOVERY.reset(token)


def test_qualification_context_rejects_production_root_and_tampered_signature(tmp_path):
    root, context = _context(tmp_path)
    tampered = deepcopy(context)
    tampered["body"]["action"] = "retire"
    with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_CONTEXT_DIGEST_INVALID"):
        qualification.verify(tampered, root=root)
    with pytest.raises(p.PolicyError, match="P4_QUALIFICATION_WORKSPACE_INVALID"):
        qualification.verify(context, root=Path("/home/dj/pocket-lab-lite"))


def test_actual_lifecycle_domain_is_empty_p3_authority_not_synthetic_fixture(tmp_path):
    root = tmp_path / "pocketlab-p4-qualification-real-domain"
    root.mkdir(mode=0o700)

    assert initialize_case_lifecycle_domain(root) is True
    domain = root / ".pocketlab-dev" / "storage-p3"
    assert (domain / "approval-key").is_file()
    assert (domain / "active.json").is_file()
    assert (domain / "repository.json").is_file()
    assert (domain / "quarantine").is_dir()
    assert (domain / "restores").is_dir()
    assert not (domain / "qualification.json").exists()
    assert not any((domain / "fixtures").iterdir())

    with pytest.raises(p.PolicyError, match="P4_REAL_LIFECYCLE_DOMAIN_EXISTS"):
        initialize_case_lifecycle_domain(root)


def test_actual_lifecycle_domain_reuse_requires_the_existing_private_domain(tmp_path):
    root = tmp_path / "pocketlab-p4-qualification-real-reuse"
    root.mkdir(mode=0o700)

    initialize_case_lifecycle_domain(root)
    assert initialize_case_lifecycle_domain(root, reuse=True) is True


def test_actual_lifecycle_domain_reuse_is_the_only_existing_domain_path(tmp_path):
    root = tmp_path / "pocketlab-p4-qualification-existing-domain"
    root.mkdir(mode=0o700)
    initialize_case_lifecycle_domain(root)
    # The actual execution adapter uses the same validated reuse path after
    # producer publication; it must not create a second lifecycle domain.
    assert (root / ".pocketlab-dev" / "storage-p3").is_dir()
    assert initialize_case_lifecycle_domain(root, reuse=True) is True


def test_actual_lifecycle_reuse_adds_only_missing_p3_support_directories(tmp_path):
    from dev_storage_authority import workspace_identity
    from dev_storage_fs import absolute_dir, identity, relative_dir
    from dev_storage_receipts import atomic_record, initialize_domain
    import os

    root = tmp_path / "pocketlab-p4-qualification-preinitialized"
    root.mkdir(mode=0o700)
    with absolute_dir(root) as repo:
        os.mkdir(".pocketlab-dev", 0o700, dir_fd=repo)
        with relative_dir(repo, ".pocketlab-dev", private=True) as parent:
            os.mkdir("storage-p3", 0o700, dir_fd=parent)
            with relative_dir(parent, "storage-p3", private=True) as domain:
                initialize_domain(domain)
                atomic_record(domain, "repository.json", {
                    "schema_version": "pocketlab-lite.dev-storage-domain/v1",
                    "repository": "dexter-lab-ctrl/pocket-lab-lite",
                    "workspace": workspace_identity(root, repo),
                    "domain": p.digest(identity(domain)),
                })
    domain = root / ".pocketlab-dev" / "storage-p3"
    assert not (domain / "restores").exists()
    assert not (domain / "quarantine").exists()
    assert initialize_case_lifecycle_domain(root, reuse=True) is True
    assert (domain / "restores").is_dir()
    assert (domain / "quarantine").is_dir()


def test_complete_empty_preservation_inventory_is_distinct_from_unproven_list(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    before = effects.baseline(workspace.root, plan,
                              preserved=preservation_envelope([], boundary="c2a"))
    approval = workspace.manager.approve(
        plan, digest=plan["plan_id"],
        intent="authorize:archive:" + plan["plan_id"])
    receipt = workspace.manager.apply(plan, digest=plan["plan_id"],
                                      approval_id=approval["approval_id"])
    inventory = preservation_envelope([], boundary="c2a")
    observed = effects.observe(
        workspace.root, plan, receipt, archive_root=workspace.archive,
        preserved=before["preservation"], preserved_after=inventory,
        independent_before=before, require_independent=True)
    assert observed["preservation_status"] == "verified"
    assert observed["preservation_complete"] is True
    assert observed["independent_before_digest"] == p.digest(before)
    assert observed["independent_after_digest"]


def test_changed_terminal_preservation_is_rejected(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    before_inventory = preservation_envelope([], boundary="c2a")
    before = effects.baseline(workspace.root, plan, preserved=before_inventory)
    approval = workspace.manager.approve(
        plan, digest=plan["plan_id"],
        intent="authorize:archive:" + plan["plan_id"])
    receipt = workspace.manager.apply(plan, digest=plan["plan_id"],
                                      approval_id=approval["approval_id"])
    changed = preservation_envelope([], boundary="different-boundary")
    with pytest.raises(p.PolicyError, match="P4_EFFECT_PRESERVATION_CHANGED"):
        effects.observe(workspace.root, plan, receipt,
                        archive_root=workspace.archive,
                        preserved=before_inventory, preserved_after=changed,
                        independent_before=before, require_independent=True)


def test_recovery_observer_rejects_unbound_generic_success(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    with pytest.raises(p.PolicyError, match="P4_RECOVERY_OBSERVATION_ACTION_INVALID"):
        effects.observe_recovery(workspace.root, plan, plan, {}, {},
                                  archive_root=workspace.archive,
                                  preserved=preservation_envelope([], boundary="c2a"),
                                  preserved_after=preservation_envelope([], boundary="c2a"))
