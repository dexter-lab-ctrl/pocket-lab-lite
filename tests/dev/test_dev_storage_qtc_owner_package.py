"""Unprivileged QTC Owner-review package and approval-helper fixtures."""
from __future__ import annotations

from pathlib import Path
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
LITE = ROOT / "scripts/dev/lite"
if str(LITE) not in sys.path:
    sys.path.insert(0, str(LITE))

import dev_storage_policy as p
import qualification_host_enrollment as enrollment
import qualification_trust_capsule as qtc


def _fixture_native_prerequisites() -> list[dict]:
    return [
        {"name": name, "path": str(path), "required": required,
         "status": "verified", "reason": "", "resolved_path": str(path),
         "sha256": format(index + 1, "x") * 64,
         "chain": [{"path": str(path), "uid": 0, "mode": 0o755,
                    "type": "regular"}]}
        for index, (name, path, required) in enumerate(qtc.NATIVE_PREREQUISITES)
    ]


@pytest.fixture(autouse=True)
def _verified_native_prerequisites(monkeypatch):
    monkeypatch.setattr(qtc, "_native_prerequisites", _fixture_native_prerequisites)


def _fake_plan() -> dict:
    source = {
        "repository": qtc.REPOSITORY,
        "branch": qtc.BRANCH,
        "commit": "a" * 40,
        "tree": "b" * 40,
        "dirty": False,
    }
    dependency = {"name": "fixture", "version": "1", "digest": "d" * 64}
    source_materialization = {
        "schema_version": "pocketlab-lite.qtc-source-materialization/v1",
        "format": "git-bundle",
        "relative_path": "source-materialization/reviewed-source.bundle",
        "sha256": hashlib.sha256(b"fixture-bundle").hexdigest(),
        "size": len(b"fixture-bundle"),
        "source_identity": {"repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
                             "commit": source["commit"], "tree": source["tree"]},
        "head": source["commit"],
    }
    bundle = {
        "source_identity": source,
        "file_digests": {"scripts/fixed.py": "c" * 64},
        "file_metadata": {"scripts/fixed.py": {
            "file_type": "regular", "git_mode": "100644",
            "installed_owner": 0, "installed_group": "root", "installed_mode": "0644",
            "protected_destination": "/opt/pocketlab-qualification/bootstrap/source/scripts/fixed.py",
            "entrypoint": False, "sha256": "c" * 64,
        }},
        "dependencies": [dependency],
        "dependency_provenance": [{
            "identity": dependency,
            "provenance": {"schema_version": "pocketlab-lite.qtc-dependency-provenance/v1",
                            "kind": "fixture"},
        }],
        "native_prerequisites": qtc._native_prerequisites(),
        "source_materialization": source_materialization,
        "interpreter": {"path": "/usr/bin/python3", "resolved_path": "/usr/bin/python3",
                        "sha256": "e" * 64},
        "architecture": "x86_64",
        "entrypoints": {"fixture": "fixture.service"},
    }
    plan = {
        "schema_version": enrollment.PLAN_VERSION,
        "plan_id": "",
        "prepared_at": "2026-12-17T21:00:00Z",
        "source_identity": source,
        "bundle": bundle,
        "scope": {"repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
                   "environment": "development-only", "purpose": "fixture"},
        "paths": {"trusted_root": "/opt/pocketlab-qualification",
                  "state_root": "/var/lib/pocketlab-qualification",
                  "run_root": "/run/pocketlab-qualification",
                  "policy": "/etc/pocketlab-lite/qtc-provisioning.json",
                  "protected_plan": "/etc/pocketlab-lite/qtc-enrollment-plan.json",
                  "staged_source": "/opt/pocketlab-qualification/bootstrap/source",
                  "staging_manifest": "/opt/pocketlab-qualification/bootstrap/staging-manifest.json"},
        "service_definitions": [],
        "required_operations": ["verify exact fixture"],
        "denied_capabilities": ["production access", "arbitrary command"],
        "persistent_state": ["keys and ledgers"],
        "rollback": {"software": "restore one approved version", "state": "preserve ledgers"},
        "owner_authorization": {"required": True, "mode": "one-consolidated-owner-authorization",
                                "status": "OWNER_AUTHORIZATION_REQUIRED",
                                "credential_handling": "Codex must not receive or relay credentials",
                                "approval_key_path": str(enrollment.OWNER_APPROVAL_PUBLIC_KEY_PATH),
                                "approval_key_id": enrollment.OWNER_APPROVAL_KEY_ID},
        "external_prerequisites": {"independent_review": "required"},
        "production_access": False,
        "qualification_execution": "not_started",
        "first_enrollment": {"fixture": True},
        "sanitized": True,
    }
    plan["plan_id"] = enrollment._plan_identity(plan)
    return plan


def _fake_bundle_writer(_root, output):
    output.write_bytes(b"fixture-bundle")
    os.chmod(output, 0o600)
    return {
        "schema_version": "pocketlab-lite.qtc-source-materialization/v1",
        "format": "git-bundle",
        "relative_path": "source-materialization/reviewed-source.bundle",
        "sha256": hashlib.sha256(b"fixture-bundle").hexdigest(),
        "size": len(b"fixture-bundle"),
        "source_identity": {"repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
                             "commit": "a" * 40, "tree": "b" * 40},
        "head": "a" * 40,
    }


def _configure_publication_fixture(monkeypatch, tmp_path):
    bootstrap = tmp_path / "bootstrap"
    bootstrap.mkdir(mode=0o700)
    (bootstrap / "source-materialization").mkdir(mode=0o700)
    etc = tmp_path / "etc"
    etc.mkdir(mode=0o700)
    publisher_input = bootstrap / "publisher-input"
    publisher_root = bootstrap / "publisher"
    publisher_source = publisher_root / "source"
    publisher_transactions = publisher_root / "transactions"
    upgrade_root = bootstrap / "publisher-upgrade"
    upgrade_input = upgrade_root / "input"
    upgrade_publisher = upgrade_root / "publisher"
    upgrade_source = upgrade_publisher / "source"
    upgrade_transactions = upgrade_publisher / "transactions"
    upgrade_history = upgrade_root / "history"
    upgrade_pending = upgrade_root / "pending"
    monkeypatch.setattr(enrollment, "PROTECTED_BOOTSTRAP_ROOT", bootstrap)
    monkeypatch.setattr(enrollment, "PROTECTED_STAGED_SOURCE", bootstrap / "source")
    monkeypatch.setattr(enrollment, "PROTECTED_PLAN", etc / "qtc-enrollment-plan.json")
    monkeypatch.setattr(enrollment, "PROTECTED_STAGING_MANIFEST", bootstrap / "staging-manifest.json")
    monkeypatch.setattr(enrollment, "PROTECTED_SOURCE_MATERIALIZATION",
                        bootstrap / "source-materialization/reviewed-source.bundle")
    monkeypatch.setattr(enrollment, "OWNER_APPROVAL_PUBLIC_KEY_PATH", etc / "qtc-owner-approval.pub")
    monkeypatch.setattr(enrollment, "PUBLISHER_INPUT_ROOT", publisher_input)
    monkeypatch.setattr(enrollment, "PUBLISHER_INPUT_PACKAGE", publisher_input / "owner-review-package")
    monkeypatch.setattr(enrollment, "PUBLISHER_INPUT_MANIFEST",
                        publisher_input / "authorized-staging-manifest.json")
    monkeypatch.setattr(enrollment, "PUBLISHER_INPUT_PUBLIC_KEY",
                        publisher_input / "owner-approval.pub")
    monkeypatch.setattr(enrollment, "PUBLISHER_ROOT", publisher_root)
    monkeypatch.setattr(enrollment, "PUBLISHER_SOURCE_ROOT", publisher_source)
    monkeypatch.setattr(enrollment, "PUBLISHER_ENTRYPOINT",
                        publisher_source / "scripts/dev/lite/qualification_host_enrollment.py")
    monkeypatch.setattr(enrollment, "ENROLLMENT_ENTRYPOINT", bootstrap / "qli-enroll")
    monkeypatch.setattr(enrollment, "PUBLISHER_TRANSACTION_ROOT", publisher_transactions)
    monkeypatch.setattr(enrollment, "PUBLICATION_STATE", etc / "qtc-publication-state.json")
    monkeypatch.setattr(enrollment, "UPGRADE_BOOTSTRAP_ROOT", upgrade_root)
    monkeypatch.setattr(enrollment, "UPGRADE_INPUT_ROOT", upgrade_input)
    monkeypatch.setattr(enrollment, "UPGRADE_INPUT_PACKAGE", upgrade_input / "owner-review-package")
    monkeypatch.setattr(enrollment, "UPGRADE_INPUT_MANIFEST", upgrade_input / "authorized-upgrade-manifest.json")
    monkeypatch.setattr(enrollment, "UPGRADE_INPUT_PUBLIC_KEY", upgrade_input / "owner-approval.pub")
    monkeypatch.setattr(enrollment, "UPGRADE_PUBLISHER_ROOT", upgrade_publisher)
    monkeypatch.setattr(enrollment, "UPGRADE_PUBLISHER_SOURCE_ROOT", upgrade_source)
    monkeypatch.setattr(enrollment, "UPGRADE_PUBLISHER_ENTRYPOINT",
                        upgrade_source / "scripts/dev/lite/qualification_host_enrollment.py")
    monkeypatch.setattr(enrollment, "UPGRADE_TRANSACTION_ROOT", upgrade_transactions)
    monkeypatch.setattr(enrollment, "UPGRADE_HISTORY_ROOT", upgrade_history)
    monkeypatch.setattr(enrollment, "UPGRADE_PENDING_ROOT", upgrade_pending)
    monkeypatch.setattr(enrollment, "UPGRADE_PENDING_PACKAGE", upgrade_pending / "owner-review-package")
    monkeypatch.setattr(enrollment, "UPGRADE_BOOTSTRAP_STATE", upgrade_root / "bootstrap-state.json")
    upgrade_candidate = upgrade_publisher / ".candidate"
    upgrade_candidate_source = upgrade_candidate / "source"
    monkeypatch.setattr(enrollment, "UPGRADE_CANDIDATE_ROOT", upgrade_candidate)
    monkeypatch.setattr(enrollment, "UPGRADE_CANDIDATE_SOURCE_ROOT", upgrade_candidate_source)
    monkeypatch.setattr(
        enrollment, "UPGRADE_CANDIDATE_ENTRYPOINT",
        upgrade_candidate_source / "scripts/dev/lite/qualification_host_enrollment.py")
    monkeypatch.setattr(enrollment, "UPGRADE_STATE", etc / "qtc-upgrade-state.json")
    monkeypatch.setattr(enrollment, "UPGRADE_LOCK", upgrade_root / ".qtc-upgrade.lock")
    monkeypatch.setattr(enrollment, "ENROLLMENT_STATE", etc / "enrollment-state.json")
    monkeypatch.setattr(enrollment, "QLI_POLICY_PATH", etc / "r01-live-qualification.json")
    monkeypatch.setattr(qtc, "POLICY_PATH", etc / "qtc-provisioning.json")
    monkeypatch.setattr(enrollment, "PUBLISHER_OWNER", os.getuid())
    monkeypatch.setattr(enrollment, "_require_publisher_context", lambda: None)
    return publisher_input, publisher_root, publisher_source, publisher_transactions


def _signed_publication_fixture(monkeypatch, tmp_path):
    input_root, publisher_root, publisher_source, transactions = \
        _configure_publication_fixture(monkeypatch, tmp_path)
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / "scripts/fixed.py").write_text("fixed\n", encoding="utf-8")
    monkeypatch.setattr(qtc, "REQUIRED_BUNDLE_FILES", ("scripts/fixed.py",))
    monkeypatch.setattr(qtc, "_validate_dependency_provenance", lambda _record: None)
    monkeypatch.setattr(qtc, "_trusted_interpreter",
                        lambda: (Path("/usr/bin/python3"), "e" * 64))
    monkeypatch.setattr(qtc, "_architecture", lambda: "x86_64")
    plan = _fake_plan()
    plan["bundle"]["file_digests"]["scripts/fixed.py"] = enrollment._file_digest(
        repo / "scripts/fixed.py")
    plan["bundle"]["file_metadata"]["scripts/fixed.py"]["sha256"] = \
        plan["bundle"]["file_digests"]["scripts/fixed.py"]
    plan["plan_id"] = enrollment._plan_identity(plan)
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: plan)
    monkeypatch.setattr(enrollment, "_git_bundle", _fake_bundle_writer)
    package = tmp_path / "owner-review-package"
    result = enrollment.prepare_review_package(repo, package)
    private_path = tmp_path / "owner.key"
    public_path = tmp_path / "owner.pub"
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat
    key = Ed25519PrivateKey.generate()
    private_path.write_bytes(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
    public_path.write_text(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                           encoding="ascii")
    os.chmod(private_path, 0o600)
    os.chmod(public_path, 0o600)
    authorized = tmp_path / "authorized-staging-manifest.json"
    enrollment.authorize_review(package, result["package_identity"], public_path,
                                private_path, authorized)
    input_root.mkdir(mode=0o700)
    publisher_root.mkdir(mode=0o700)
    transactions.mkdir(mode=0o700)
    shutil.copytree(package, input_root / "owner-review-package")
    shutil.copytree(package / "bundle", publisher_source)
    shutil.copyfile(authorized, input_root / "authorized-staging-manifest.json")
    shutil.copyfile(public_path, input_root / "owner-approval.pub")
    os.chmod(input_root / "authorized-staging-manifest.json", 0o600)
    os.chmod(input_root / "owner-approval.pub", 0o600)
    input_root.chmod(0o700)
    publisher_source.chmod(0o700)
    return result, package, authorized, public_path, plan


def _prepare_upgrade_package(monkeypatch, tmp_path):
    upgrade_plan = _fake_plan()
    upgrade_source = dict(upgrade_plan["source_identity"])
    upgrade_source.update(commit="d" * 40, tree="e" * 40)
    upgrade_plan["source_identity"] = upgrade_source
    upgrade_plan["bundle"]["source_identity"] = upgrade_source
    materialization = dict(upgrade_plan["bundle"]["source_materialization"])
    materialization.update(source_identity={
        "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
        "commit": "d" * 40, "tree": "e" * 40,
    }, head="d" * 40)
    upgrade_plan["bundle"]["source_materialization"] = materialization
    upgrade_plan["bundle"]["file_digests"]["scripts/fixed.py"] = enrollment._file_digest(
        tmp_path / "repo" / "scripts/fixed.py")
    upgrade_plan["bundle"]["file_metadata"]["scripts/fixed.py"]["sha256"] = \
        upgrade_plan["bundle"]["file_digests"]["scripts/fixed.py"]
    upgrade_plan["plan_id"] = enrollment._plan_identity(upgrade_plan)
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: upgrade_plan)

    def _upgrade_bundle_writer(_root, output):
        observed = _fake_bundle_writer(_root, output)
        observed["source_identity"] = materialization["source_identity"]
        observed["head"] = "d" * 40
        return observed

    monkeypatch.setattr(enrollment, "_git_bundle", _upgrade_bundle_writer)
    package = tmp_path.parent / (tmp_path.name + "-owner-review-package-upgrade")
    result = enrollment.prepare_review_package(tmp_path / "repo", package)
    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_PUBLISHER_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_TRANSACTION_ROOT.mkdir(mode=0o700)
    shutil.copytree(package, enrollment.UPGRADE_INPUT_PACKAGE)
    shutil.copytree(package / "bundle", enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT,
                    dirs_exist_ok=True)
    public_path = tmp_path / "owner.pub"
    shutil.copyfile(public_path, enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)
    return result, package, upgrade_plan


def test_publish_approved_package_verifies_fixture_and_replays_exactly(
    monkeypatch, tmp_path
):
    result, _package, _authorized, _public_path, plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    published = enrollment.publish_approved_package(result["package_identity"])
    assert published["status"] == "PUBLISH_APPROVED_PACKAGE_PUBLISHED"
    assert p.decode(enrollment.PROTECTED_PLAN.read_bytes())["owner_authorization"]["status"] == \
        "OWNER_APPROVED"
    assert enrollment.PROTECTED_PLAN.stat().st_uid == os.getuid()
    assert enrollment.PROTECTED_PLAN.stat().st_mode & 0o777 == 0o600
    assert enrollment.OWNER_APPROVAL_PUBLIC_KEY_PATH.stat().st_mode & 0o777 == 0o644
    assert enrollment.PROTECTED_STAGING_MANIFEST.stat().st_mode & 0o777 == 0o600
    assert enrollment.PROTECTED_SOURCE_MATERIALIZATION.stat().st_mode & 0o777 == 0o600
    state = p.decode(enrollment.PUBLICATION_STATE.read_bytes())
    assert state["status"] == "PUBLISHED"
    assert state["published_artifacts"] == [
        "plan", "owner_approval_public_key", "staging_manifest", "source_materialization"
    ]
    assert state["plan_id"] == plan["plan_id"]
    replay = enrollment.publish_approved_package(result["package_identity"])
    assert replay["status"] == "PUBLISH_APPROVED_PACKAGE_REUSED"


def test_authorized_upgrade_preserves_previous_publication_and_binds_replacement(
    monkeypatch, tmp_path
):
    result, package, _authorized, public_path, old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "QLI_POLICY_PATH", tmp_path / "etc" / "r01-live-qualification.json")
    monkeypatch.setattr(enrollment, "_protected_plan",
                        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    monkeypatch.setattr(enrollment, "_require_upgrade_publisher_context", lambda: None)
    real_preserve = enrollment._copy_preserved_file
    def _preserve_without_host_qtc_policy(source, destination, **kwargs):
        if source == qtc.POLICY_PATH:
            return
        return real_preserve(source, destination, **kwargs)
    monkeypatch.setattr(enrollment, "_copy_preserved_file", _preserve_without_host_qtc_policy)

    upgrade_plan = _fake_plan()
    upgrade_source = dict(upgrade_plan["source_identity"])
    upgrade_source.update(commit="d" * 40, tree="e" * 40)
    upgrade_plan["source_identity"] = upgrade_source
    upgrade_plan["bundle"]["source_identity"] = upgrade_source
    materialization = dict(upgrade_plan["bundle"]["source_materialization"])
    materialization.update(source_identity={
        "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
        "commit": "d" * 40, "tree": "e" * 40,
    }, head="d" * 40)
    upgrade_plan["bundle"]["source_materialization"] = materialization
    upgrade_plan["bundle"]["file_digests"]["scripts/fixed.py"] = enrollment._file_digest(
        tmp_path / "repo" / "scripts/fixed.py")
    upgrade_plan["bundle"]["file_metadata"]["scripts/fixed.py"]["sha256"] = \
        upgrade_plan["bundle"]["file_digests"]["scripts/fixed.py"]
    upgrade_plan["plan_id"] = enrollment._plan_identity(upgrade_plan)
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: upgrade_plan)
    def _upgrade_bundle_writer(_root, output):
        observed = _fake_bundle_writer(_root, output)
        observed["source_identity"] = materialization["source_identity"]
        observed["head"] = "d" * 40
        return observed
    monkeypatch.setattr(enrollment, "_git_bundle", _upgrade_bundle_writer)
    package2 = tmp_path.parent / (tmp_path.name + "-owner-review-package-upgrade")
    result2 = enrollment.prepare_review_package(tmp_path / "repo", package2)

    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_PUBLISHER_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_TRANSACTION_ROOT.mkdir(mode=0o700)
    shutil.copytree(package2, enrollment.UPGRADE_INPUT_PACKAGE)
    shutil.copytree(package2 / "bundle", enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT,
                    dirs_exist_ok=True)
    shutil.copyfile(public_path, enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)
    private_path = tmp_path / "owner.key"

    authorized = enrollment.authorize_upgrade(
        result2["package_identity"], public_path, private_path)
    assert authorized["status"] == "OWNER_UPGRADE_AUTHORIZATION_PREPARED"
    reused = enrollment.authorize_upgrade(
        result2["package_identity"], public_path, tmp_path / "not-read-on-reuse.key")
    assert reused["status"] == "OWNER_UPGRADE_AUTHORIZATION_REUSED"
    assert reused["authorization_reused"] is True
    assert reused["manifest_digest"] == authorized["manifest_digest"]
    real_replace = enrollment._replace_protected_file
    calls = {"count": 0}
    def _interrupt_after_one_replacement(*args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise enrollment.EnrollmentError("QTC_FIXTURE_UPGRADE_INTERRUPTION")
        return real_replace(*args, **kwargs)
    monkeypatch.setattr(enrollment, "_replace_protected_file", _interrupt_after_one_replacement)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_FIXTURE_UPGRADE_INTERRUPTION"):
        enrollment.upgrade_approved_package(result2["package_identity"])
    assert p.decode(enrollment.PUBLICATION_STATE.read_bytes())["status"] == "PUBLISHING"
    assert p.decode(enrollment.UPGRADE_STATE.read_bytes())["status"] == "HISTORICAL_PRESERVED"
    monkeypatch.setattr(enrollment, "_replace_protected_file", real_replace)
    published = enrollment.upgrade_approved_package(result2["package_identity"])
    assert published["status"] == "UPGRADE_PUBLICATION_PUBLISHED"
    replay = enrollment.upgrade_approved_package(result2["package_identity"])
    assert replay["status"] == "UPGRADE_PUBLICATION_REUSED"
    state = p.decode(enrollment.UPGRADE_STATE.read_bytes())
    assert state["status"] == "PUBLISHED"
    assert state["previous"]["plan_id"] == old_plan["plan_id"]
    assert state["replacement"]["plan_id"] == upgrade_plan["plan_id"]
    assert (enrollment.UPGRADE_TRANSACTION_ROOT / upgrade_plan["plan_id"] /
            "previous/plan.json").exists()
    assert p.decode(enrollment.PROTECTED_PLAN.read_bytes())["plan_id"] == upgrade_plan["plan_id"]
    assert enrollment.PUBLICATION_STATE.exists()
    rolled_back = enrollment.rollback_upgrade(upgrade_plan["plan_id"])
    assert rolled_back["status"] == "UPGRADE_ROLLED_BACK"
    assert p.decode(enrollment.PROTECTED_PLAN.read_bytes())["plan_id"] == old_plan["plan_id"]
    assert p.decode(enrollment.UPGRADE_STATE.read_bytes())["status"] == "ROLLED_BACK"


def test_historical_upgrade_replay_accepts_preserved_upgrade_manifest(
    monkeypatch, tmp_path
):
    result, _package, _authorized, public_path, old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_protected_plan",
                        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    monkeypatch.setattr(enrollment, "_require_upgrade_publisher_context", lambda: None)
    upgrade_result, upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)
    private_path = tmp_path / "owner.key"
    enrollment.authorize_upgrade(
        upgrade_result["package_identity"], public_path, private_path)

    transaction_id = "f" * 64
    previous_root = enrollment.UPGRADE_TRANSACTION_ROOT / transaction_id / "previous"
    previous_root.mkdir(mode=0o700, parents=True)
    old_manifest = p.decode(enrollment.UPGRADE_INPUT_MANIFEST.read_bytes())
    old_public_key = public_path.read_text(encoding="ascii").strip()
    previous = {
        "package_identity": upgrade_result["package_identity"],
        "plan_id": upgrade_plan["plan_id"],
        "plan_digest": enrollment._plan_digest(upgrade_plan),
        "bundle_digest": p.digest(upgrade_plan["bundle"]),
        "source_bundle_digest": upgrade_plan["bundle"]["source_materialization"]["sha256"],
        "source_commit": upgrade_plan["source_identity"]["commit"],
        "source_tree": upgrade_plan["source_identity"]["tree"],
        "publication_transaction_id": transaction_id,
        "publication_manifest_digest": p.digest(old_manifest),
        "enrollment_plan_id": upgrade_plan["plan_id"],
        "enrollment_status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "qli_policy_digest": None, "qli_policy_revision": None,
        "authority_epoch": None, "delegation_revision": None,
        "qtc_policy_revision": None, "qtc_authority_epoch": None,
        "qtc_delegation_revision": None,
        "owner_key_id": enrollment.OWNER_APPROVAL_KEY_ID,
        "owner_public_key": old_public_key,
    }
    enrollment._write_json(previous_root / "binding.json", previous,
                           owner=enrollment.PUBLISHER_OWNER, mode=0o600)
    enrollment._write_json(previous_root / "plan.json", upgrade_plan,
                           owner=enrollment.PUBLISHER_OWNER, mode=0o600)
    enrollment._write_json(previous_root / "staging-manifest.json", old_manifest,
                           owner=enrollment.PUBLISHER_OWNER, mode=0o600)
    enrollment._write_json(previous_root / "publication-state.json", {
        "status": "PUBLISHED", "package_identity": upgrade_result["package_identity"],
        "plan_id": upgrade_plan["plan_id"],
        "plan_digest": enrollment._plan_digest(upgrade_plan),
        "bundle_digest": p.digest(upgrade_plan["bundle"]),
        "manifest_digest": p.digest(old_manifest),
    }, owner=enrollment.PUBLISHER_OWNER, mode=0o600)
    shutil.copyfile(public_path, previous_root / "owner-approval.pub")
    os.chmod(previous_root / "owner-approval.pub", 0o644)
    shutil.copyfile(upgrade_package / enrollment.SOURCE_MATERIALIZATION_RELATIVE,
                    previous_root / "reviewed-source.bundle")
    os.chmod(previous_root / "reviewed-source.bundle", 0o600)

    replacement = enrollment._upgrade_replacement_binding(
        upgrade_plan, upgrade_result["package_identity"], enrollment._upgrade_contract())
    state = enrollment._upgrade_state_new(transaction_id, previous, replacement)
    state.update(status="PUBLISHED", phase="PUBLISHED")
    enrollment._upgrade_state_write(state)
    replay_previous, details = enrollment._historical_upgrade_binding_for_retry(
        upgrade_plan, upgrade_result["package_identity"], state)
    assert replay_previous == previous
    assert details["manifest"]["upgrade_authorization"]["authorization_mode"] == \
        "protected-software-upgrade"


def test_forward_recovery_binds_failed_checkpoint_and_preserves_it(
    monkeypatch, tmp_path
):
    result, _package, _authorized, public_path, old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_protected_plan",
                        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    monkeypatch.setattr(enrollment, "_require_upgrade_publisher_context", lambda: None)
    upgrade_result, _upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)
    private_path = tmp_path / "owner.key"
    failed_replacement = enrollment._upgrade_replacement_binding(
        old_plan, result["package_identity"], enrollment._upgrade_contract())
    previous = {
        "package_identity": result["package_identity"],
        "plan_id": old_plan["plan_id"],
        "plan_digest": enrollment._plan_digest(old_plan),
        "bundle_digest": p.digest(old_plan["bundle"]),
        "source_bundle_digest": old_plan["bundle"]["source_materialization"]["sha256"],
        "source_commit": old_plan["source_identity"]["commit"],
        "source_tree": old_plan["source_identity"]["tree"],
        "publication_transaction_id": old_plan["plan_id"],
        "publication_manifest_digest": p.digest(
            p.decode(enrollment.PROTECTED_STAGING_MANIFEST.read_bytes())),
        "enrollment_plan_id": old_plan["plan_id"],
        "enrollment_status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "qli_policy_digest": None, "qli_policy_revision": None,
        "authority_epoch": None, "delegation_revision": None,
        "qtc_policy_revision": None, "qtc_authority_epoch": None,
        "qtc_delegation_revision": None,
        "owner_key_id": enrollment.OWNER_APPROVAL_KEY_ID,
        "owner_public_key": public_path.read_text(encoding="ascii").strip(),
    }
    failed_state = enrollment._upgrade_state_new(
        old_plan["plan_id"], previous, failed_replacement)
    failed_state.update(status="RECONCILIATION_REQUIRED",
                        phase="RECONCILIATION_REQUIRED",
                        reason_codes=["QTC_POLICY_SIGNATURE_INVALID"],
                        effects=["replacement_publication_verified",
                                 "replacement_source_materialized",
                                 "enrollment_reconciliation_started"])
    enrollment._upgrade_state_write(failed_state)
    recovery = {
        "mode": "forward-recovery-after-reconciliation-required",
        "failed_transaction_id": old_plan["plan_id"],
        "failed_package_identity": result["package_identity"],
        "failed_plan_id": old_plan["plan_id"],
        "failed_plan_digest": enrollment._plan_digest(old_plan),
        "failed_bundle_digest": p.digest(old_plan["bundle"]),
        "failed_source_bundle_digest": old_plan["bundle"]["source_materialization"]["sha256"],
        "failed_source_commit": old_plan["source_identity"]["commit"],
        "failed_source_tree": old_plan["source_identity"]["tree"],
        "failed_reason_codes": ["QTC_POLICY_SIGNATURE_INVALID"],
        "completed_effects": failed_state["effects"],
        "preserved_paths": [],
        "effective_publication_transaction_id": old_plan["plan_id"],
        "effective_qli_policy_digest": "a" * 64,
        "effective_qtc_policy_digest": "b" * 64,
        "enrollment_status": "ENROLLMENT_RECONCILIATION_REQUIRED",
    }
    details = {
        "publication": p.decode(enrollment.PUBLICATION_STATE.read_bytes()),
        "plan": old_plan,
        "manifest": p.decode(enrollment.PROTECTED_STAGING_MANIFEST.read_bytes()),
        "public_key": public_path.read_text(encoding="ascii").strip(),
        "enrollment": {"status": "ENROLLMENT_RECONCILIATION_REQUIRED",
                       "plan_id": old_plan["plan_id"]},
        "recovery": recovery,
    }
    monkeypatch.setattr(enrollment, "_forward_recovery_binding",
                        lambda _plan, _package, _state: (previous, details))

    authorized = enrollment.authorize_upgrade(
        upgrade_result["package_identity"], public_path, private_path)
    assert authorized["status"] == "OWNER_UPGRADE_AUTHORIZATION_PREPARED"
    assert authorized["recovery_transaction_id"] == old_plan["plan_id"]
    published = enrollment.upgrade_approved_package(upgrade_result["package_identity"])
    assert published["status"] == "UPGRADE_PUBLICATION_PUBLISHED"
    state = p.decode(enrollment.UPGRADE_STATE.read_bytes())
    assert state["status"] == "PUBLISHED"
    assert state["recovery"] == recovery
    assert state["previous"]["package_identity"] == result["package_identity"]
    assert state["replacement"]["package_identity"] == upgrade_result["package_identity"]
    preserved_failed = (enrollment.UPGRADE_TRANSACTION_ROOT / upgrade_plan["plan_id"] /
                        "previous/failed-upgrade-state.json")
    assert p.decode(preserved_failed.read_bytes())["reason_codes"] == [
        "QTC_POLICY_SIGNATURE_INVALID"
    ]
    assert p.decode(enrollment.PUBLICATION_STATE.read_bytes())["package_identity"] == \
        upgrade_result["package_identity"]


def test_administrative_readback_recovery_binds_current_effective_lineage(
    monkeypatch, tmp_path
):
    result, _package, _authorized, public_path, current_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_protected_plan",
                        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    monkeypatch.setattr(enrollment, "_require_upgrade_publisher_context", lambda: None)
    current_previous, current_details = enrollment._historical_installation_binding()
    failed_transaction_id = "f" * 64
    prior_transaction_id = "a" * 64
    current_previous["publication_transaction_id"] = failed_transaction_id
    failed_replacement = enrollment._upgrade_replacement_binding(
        current_plan, result["package_identity"], enrollment._upgrade_contract())
    publication = dict(current_details["publication"])
    publication.update(transaction_id=failed_transaction_id,
                       package_identity=result["package_identity"],
                       plan_id=current_plan["plan_id"])
    enrollment._write_json(enrollment.qtc.POLICY_PATH, {"fixture": True},
                           owner=enrollment.PUBLISHER_OWNER, mode=0o644)
    qli_policy = {
        "source_head": current_plan["source_identity"]["commit"],
        "source_tree": current_plan["source_identity"]["tree"],
        "authority_epoch": "epoch-current", "delegation_revision": "delegation-current",
    }
    enrollment_state = {
        "status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "plan_id": current_plan["plan_id"],
        "upgrade_transaction_id": failed_transaction_id,
        "reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "production_access": False, "qualification_execution": "not_started",
        "phases": {"07_readiness": {"status": "BLOCKED",
                                     "reason_codes": ["P4_ANCHOR_UNAVAILABLE"]}},
    }
    old_recovery = {
        "mode": enrollment.UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
        "failed_transaction_id": prior_transaction_id,
        "failed_package_identity": "1" * 64,
        "failed_plan_id": "2" * 64,
        "failed_reason_codes": ["QTC_POLICY_SIGNATURE_INVALID"],
    }
    state = enrollment._upgrade_state_new(
        failed_transaction_id, {"historical": True}, failed_replacement,
        recovery=old_recovery)
    state.update(
        status="RECONCILIATION_REQUIRED", phase="RECONCILIATION_REQUIRED",
        reason_codes=["P4_ANCHOR_UNAVAILABLE"],
        effects=["failed_upgrade_preserved", "historical_installation_preserved",
                 "replacement_publication_verified", "replacement_source_materialized",
                 "enrollment_reconciliation_started"],
    )
    details = {
        "publication": publication,
        "plan": current_plan,
        "manifest": current_details["manifest"],
        "public_key": public_path.read_text(encoding="ascii").strip(),
        "enrollment": enrollment_state,
        "qli_policy": qli_policy,
        "qli_digest": "3" * 64,
        "qtc_policy": {"policy_revision": "qtc-current"},
    }
    enrollment._write_json(enrollment.qtc.POLICY_PATH, {"fixture": True},
                           owner=enrollment.PUBLISHER_OWNER, mode=0o644)
    monkeypatch.setattr(enrollment, "_historical_installation_binding",
                        lambda: (current_previous, details))
    upgrade_result, _upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)
    (enrollment.UPGRADE_TRANSACTION_ROOT / prior_transaction_id).mkdir(
        mode=0o700, parents=True)

    previous, bound = enrollment._administrative_readback_recovery_binding(
        upgrade_plan, upgrade_result["package_identity"], state)
    recovery = bound["recovery"]
    assert previous == current_previous
    assert recovery["mode"] == enrollment.UPGRADE_RECOVERY_ADMIN_READ_MODE
    assert recovery["failed_transaction_id"] == failed_transaction_id
    assert recovery["failed_reason_codes"] == ["P4_ANCHOR_UNAVAILABLE"]
    assert recovery["prior_recovery_transaction_id"] == prior_transaction_id
    assert recovery["prior_recovery_digest"] == p.digest(old_recovery)
    assert recovery["effective_source_commit"] == current_plan["source_identity"]["commit"]
    assert recovery["observed_failure"]["phase"] == "07_readiness"


def test_service_start_recovery_binds_workspace_continuity_and_prior_lineage(
    monkeypatch, tmp_path
):
    result, _package, _authorized, public_path, current_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_protected_plan",
                        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    current_previous, current_details = enrollment._historical_installation_binding()
    failed_transaction_id = "f" * 64
    prior_transaction_id = "a" * 64
    current_previous["publication_transaction_id"] = failed_transaction_id
    failed_replacement = enrollment._upgrade_replacement_binding(
        current_plan, result["package_identity"], enrollment._upgrade_contract())
    publication = dict(current_details["publication"])
    publication.update(transaction_id=failed_transaction_id,
                       package_identity=result["package_identity"],
                       plan_id=current_plan["plan_id"])
    policy_workspace = "p" * 64
    ledger_workspace = policy_workspace
    qli_policy = {
        "source_head": current_plan["source_identity"]["commit"],
        "source_tree": current_plan["source_identity"]["tree"],
        "workspace": policy_workspace,
        "c3": {"workspace": policy_workspace},
        "anchor": {"workspace": policy_workspace},
        "authority_epoch": "epoch-current", "delegation_revision": "delegation-current",
    }
    enrollment_state = {
        "status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "plan_id": current_plan["plan_id"],
        "upgrade_transaction_id": failed_transaction_id,
        "reason_codes": ["QTC_SERVICE_START_FAILED"],
        "production_access": False, "qualification_execution": "not_started",
        "phases": {"07_readiness": {"status": "BLOCKED",
                                     "reason_codes": ["QTC_SERVICE_START_FAILED"]}},
    }
    old_recovery = {
        "mode": enrollment.UPGRADE_RECOVERY_ADMIN_READ_MODE,
        "failed_transaction_id": prior_transaction_id,
        "failed_package_identity": "1" * 64,
        "failed_plan_id": "2" * 64,
        "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
    }
    state = enrollment._upgrade_state_new(
        failed_transaction_id, {"historical": True}, failed_replacement,
        recovery=old_recovery)
    state.update(
        status="RECONCILIATION_REQUIRED", phase="RECONCILIATION_REQUIRED",
        reason_codes=["QTC_SERVICE_START_FAILED"],
        effects=["failed_upgrade_preserved", "historical_installation_preserved",
                 "replacement_publication_verified", "replacement_source_materialized",
                 "enrollment_reconciliation_started"],
    )
    details = {
        "publication": publication,
        "plan": current_plan,
        "manifest": current_details["manifest"],
        "public_key": public_path.read_text(encoding="ascii").strip(),
        "enrollment": enrollment_state,
        "qli_policy": qli_policy,
        "qli_digest": "3" * 64,
        "qtc_policy": {"policy_revision": "qtc-current"},
    }
    enrollment._write_json(enrollment.qtc.POLICY_PATH, {"fixture": True},
                           owner=enrollment.PUBLISHER_OWNER, mode=0o644)
    monkeypatch.setattr(enrollment, "_historical_installation_binding",
                        lambda: (current_previous, details))
    monkeypatch.setattr(enrollment, "_read_c3_ledger_workspace",
                        lambda _policy: ledger_workspace)
    upgrade_result, _upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)
    (enrollment.UPGRADE_TRANSACTION_ROOT / prior_transaction_id).mkdir(
        mode=0o700, parents=True)

    previous, bound = enrollment._service_start_recovery_binding(
        upgrade_plan, upgrade_result["package_identity"], state)
    recovery = bound["recovery"]
    assert previous == current_previous
    assert recovery["mode"] == enrollment.UPGRADE_RECOVERY_SERVICE_START_MODE
    assert recovery["failed_transaction_id"] == failed_transaction_id
    assert recovery["failed_reason_codes"] == ["QTC_SERVICE_START_FAILED"]
    assert recovery["effective_c3_ledger_workspace"] == ledger_workspace
    assert recovery["observed_failure"]["policy_workspace"] == policy_workspace
    assert recovery["observed_failure"]["c3_ledger_workspace"] == ledger_workspace
    assert recovery["prior_recovery_transaction_id"] == prior_transaction_id
    assert recovery["prior_recovery_digest"] == p.digest(old_recovery)

    normal_previous = dict(current_previous)
    normal_previous["plan_id"] = failed_transaction_id
    normal_details = dict(details)
    normal_details["publication"] = dict(publication)
    normal_details["publication"]["plan_id"] = failed_transaction_id
    normal_details["enrollment"] = dict(enrollment_state)
    normal_details["enrollment"]["plan_id"] = failed_transaction_id
    normal_details["enrollment"]["reason_codes"] = ["P4_ANCHOR_UNAVAILABLE"]
    normal_details["enrollment"]["phases"] = {
        "07_readiness": {"status": "BLOCKED",
                         "reason_codes": ["P4_ANCHOR_UNAVAILABLE"]}
    }
    monkeypatch.setattr(enrollment, "_historical_installation_binding",
                        lambda: (normal_previous, normal_details))
    normal_replacement = dict(failed_replacement)
    normal_replacement["plan_id"] = failed_transaction_id
    normal_state = enrollment._upgrade_state_new(
        failed_transaction_id, normal_previous, normal_replacement)
    normal_state.update(
        status="RECONCILIATION_REQUIRED", phase="RECONCILIATION_REQUIRED",
        reason_codes=["P4_ANCHOR_UNAVAILABLE"],
        effects=["historical_installation_preserved",
                 "replacement_publication_verified", "replacement_source_materialized",
                 "enrollment_reconciliation_started"],
    )
    normal_state = enrollment._record_upgrade_failure(
        normal_state, "P4_ANCHOR_UNAVAILABLE", phase="07_readiness")
    (enrollment.UPGRADE_TRANSACTION_ROOT / failed_transaction_id).mkdir(
        mode=0o700, parents=True, exist_ok=True)
    normal_plan = dict(upgrade_plan)
    normal_plan["plan_id"] = "c" * 64
    normal_plan["scope"] = dict(upgrade_plan["scope"])
    normal_plan["scope"]["interrupted_upgrade"] = {
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": normal_replacement["package_identity"],
        "failed_plan_id": normal_replacement["plan_id"],
        "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "failed_phase": "07_readiness",
        "failed_state_digest": p.digest(normal_state),
    }
    _previous, normal_bound = enrollment._service_start_recovery_binding(
        normal_plan, "d" * 64, normal_state)
    assert normal_bound["recovery"]["mode"] == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE
    assert normal_bound["recovery"]["prior_recovery_transaction_id"] == \
        failed_transaction_id

    normal_details["qli_policy"]["workspace"] = "q" * 64
    normal_details["qli_policy"]["c3"]["workspace"] = "q" * 64
    normal_details["qli_policy"]["anchor"]["workspace"] = "q" * 64
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_RECOVERY_WORKSPACE_CHECKPOINT_INVALID"):
        enrollment._service_start_recovery_binding(
            normal_plan, "d" * 64, normal_state)


def test_mutable_service_failure_keeps_recovery_lineage_and_selects_operational_recovery():
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": ["QTC_SERVICE_NOT_ACTIVE:pocketlab-qualification-signer.service"],
        "transaction_id": "b" * 64,
        "replacement": {"package_identity": "c" * 64, "plan_id": "d" * 64},
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_SERVICE_START_MODE,
            "failed_transaction_id": "a" * 64,
            "failed_package_identity": "e" * 64,
            "failed_plan_id": "f" * 64,
            "failed_reason_codes": ["QTC_SERVICE_START_FAILED"],
        },
    }
    assert enrollment._recovery_checkpoint_kind(state) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE


def test_anchor_unavailable_is_bounded_operational_retry_after_recovery():
    transaction_id = "a" * 64
    package_identity = "b" * 64
    plan_id = "c" * 64
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "transaction_id": transaction_id,
        "replacement": {"package_identity": package_identity, "plan_id": plan_id},
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
            "failed_transaction_id": transaction_id,
            "failed_package_identity": package_identity,
            "failed_plan_id": plan_id,
            "failed_reason_codes": ["QTC_SERVICE_NOT_ACTIVE:pocketlab-qualification-signer.service"],
        },
    }

    assert enrollment._is_repairable_operational_failure(
        "P4_ANCHOR_UNAVAILABLE")
    assert enrollment._reconciliation_recovery_mode(state) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE


def test_reason_code_only_operational_state_is_not_retryable():
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "production_access": False,
        "qualification_execution": "not_started",
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
            "failed_transaction_id": "a" * 64,
            "failed_package_identity": "b" * 64,
            "failed_plan_id": "c" * 64,
            "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        },
    }
    assert enrollment._reconciliation_recovery_mode(state) is None


def test_legacy_unit_transition_checkpoint_is_bound_to_exact_effects(monkeypatch):
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": [enrollment.UNIT_TRANSITION_FAILURE_CODE],
        "resumable": False,
        "transaction_id": "a" * 64,
        "previous": {
            "package_identity": "b" * 64,
            "plan_id": "c" * 64,
            "plan_digest": "d" * 64,
            "bundle_digest": "e" * 64,
            "source_bundle_digest": "f" * 64,
            "source_commit": "1" * 40,
            "source_tree": "2" * 40,
            "publication_transaction_id": "3" * 64,
        },
        "replacement": {"package_identity": "4" * 64, "plan_id": "a" * 64},
        "effects": [
            "historical_installation_preserved",
            "replacement_publication_verified",
            "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
    }
    monkeypatch.setattr(enrollment, "_legacy_service_unit_transition_is_bound",
                        lambda: True)

    assert enrollment._unit_transition_retry_state_is_bound(state)
    assert enrollment._recovery_checkpoint_kind(state) == \
        enrollment.UPGRADE_RECOVERY_UNIT_TRANSITION_MODE
    assert enrollment._reconciliation_recovery_mode(state) == \
        enrollment.UPGRADE_RECOVERY_UNIT_TRANSITION_MODE

    missing_effect = dict(state)
    missing_effect["effects"] = list(state["effects"][:-1])
    assert not enrollment._unit_transition_retry_state_is_bound(missing_effect)


def test_containment_binding_recovery_allows_only_bound_empty_cgroup_transition(
        monkeypatch, tmp_path
):
    transactions = tmp_path / "transactions"
    transactions.mkdir()
    failed_transaction = "a" * 64
    for transaction in (failed_transaction, "b" * 64, "c" * 64):
        (transactions / transaction).mkdir()
    monkeypatch.setattr(enrollment, "UPGRADE_TRANSACTION_ROOT", transactions)

    resource_scope = {
        "cpu_max": "90000 100000", "memory_bytes": 1024 * 1024 * 1024,
        "processes": 128,
    }
    previous_qli = {
        "source_head": "1" * 40, "source_tree": "2" * 40,
        "cgroup_identity": "3" * 64,
    }
    state = {
        "status": "SOURCE_MATERIALIZED",
        "production_access": False,
        "qualification_execution": "not_started",
        "transaction_id": "d" * 64,
        "effects": [
            "historical_installation_preserved",
            "replacement_publication_verified",
            "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "replacement": {
            "source_commit": "4" * 40, "source_tree": "5" * 40,
        },
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
            "failed_reason_codes": [enrollment.CONTAINMENT_BINDING_FAILURE_CODE],
            "failed_transaction_id": failed_transaction,
            "effective_qli_policy_digest": p.digest(previous_qli),
            "effective_source_commit": previous_qli["source_head"],
            "effective_source_tree": previous_qli["source_tree"],
        },
    }
    containment = {
        "cgroup": {
            "path": "/sys/fs/cgroup/pocketlab-qualification",
            "populated": False,
            "identity": "6" * 64,
            "resource_scope_digest": p.digest(resource_scope),
        }
    }
    replacement_qli = {
        "source_head": "4" * 40, "source_tree": "5" * 40,
        "cgroup_parent": "/sys/fs/cgroup/pocketlab-qualification",
        "cgroup_identity": "7" * 64,
    }

    assert enrollment._containment_binding_transition_is_bound(
        state, replacement_qli, containment, resource_scope, previous_qli)

    changed = dict(containment)
    changed["cgroup"] = dict(containment["cgroup"], populated=True)
    assert not enrollment._containment_binding_transition_is_bound(
        state, replacement_qli, changed, resource_scope, previous_qli)

    changed = dict(containment)
    changed["cgroup"] = dict(containment["cgroup"], path="/tmp/not-fixed")
    assert not enrollment._containment_binding_transition_is_bound(
        state, replacement_qli, changed, resource_scope, previous_qli)


def test_bootstrap_accepts_active_replacement_after_legacy_predecessor(
        monkeypatch, tmp_path
):
    """A refreshed package may have become the active failed replacement."""
    _configure_publication_fixture(monkeypatch, tmp_path)
    predecessor_transaction = "b" * 64
    current_transaction = "a" * 64
    current_package = "4" * 64
    previous_package = "c" * 64
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": [enrollment.UNIT_TRANSITION_FAILURE_CODE],
        "resumable": False,
        "transaction_id": current_transaction,
        "previous": {
            "package_identity": previous_package,
            "publication_transaction_id": predecessor_transaction,
        },
        "replacement": {"package_identity": current_package},
        "effects": [
            "historical_installation_preserved",
            "replacement_publication_verified",
            "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
    }
    bootstrap_state = {
        "status": "REFRESHED",
        "failed_transaction_id": predecessor_transaction,
        "base_transaction_id": predecessor_transaction,
        "previous_package_identity": previous_package,
        "replacement_package_identity": current_package,
    }
    monkeypatch.setattr(enrollment, "_upgrade_state_read", lambda: state)
    monkeypatch.setattr(
        enrollment, "_recovery_checkpoint_kind",
        lambda _state: enrollment.UPGRADE_RECOVERY_UNIT_TRANSITION_MODE,
    )

    assert enrollment._unactivated_upgrade_bootstrap_base(
        current_package, {}, bootstrap_state) is None


def test_normal_existing_host_operational_failure_supports_exact_retry(
        monkeypatch, tmp_path
):
    """A normal upgrade may resume after a bound phase-07 service repair."""
    result, _package, _authorized, public_path, _old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(
        enrollment, "_protected_plan",
        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    monkeypatch.setattr(enrollment, "_require_upgrade_publisher_context", lambda: None)
    upgrade_result, _upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)
    enrollment.authorize_upgrade(
        upgrade_result["package_identity"], public_path, tmp_path / "owner.key")
    enrollment.upgrade_approved_package(upgrade_result["package_identity"])

    def materialize_fixture(_bundle, destination, plan, *, owner):
        destination.mkdir(mode=0o700, parents=True)
        (destination / ".git").mkdir(mode=0o700)
        return {"status": "SOURCE_MATERIALIZATION_PUBLISHED",
                "source": plan["source_identity"], "owner": owner}

    monkeypatch.setattr(enrollment, "_materialize_git_bundle", materialize_fixture)
    monkeypatch.setattr(enrollment, "_ensure_upgrade_enrollment_entrypoint",
                        lambda *args, **kwargs: None)
    enrollment.materialize_staged_source()
    state = p.decode(enrollment.UPGRADE_STATE.read_bytes())
    state["effects"] = sorted(set(state["effects"] + [
        "enrollment_reconciliation_started"]))
    enrollment._upgrade_state_write(state)
    failed = enrollment._record_upgrade_failure(
        state, "P4_ANCHOR_UNAVAILABLE", phase="07_readiness")

    assert "recovery" not in failed
    assert enrollment._normal_operational_retry_state_is_bound(failed)
    assert enrollment._recovery_checkpoint_kind(failed) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE
    assert enrollment._reconciliation_recovery_mode(failed) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE

    reused_authorization = enrollment.authorize_upgrade(
        upgrade_result["package_identity"], public_path,
        tmp_path / "not-read-on-exact-retry.key")
    assert reused_authorization["status"] == "OWNER_UPGRADE_AUTHORIZATION_REUSED"
    assert enrollment.upgrade_approved_package(
        upgrade_result["package_identity"])["status"] == "UPGRADE_PUBLICATION_REUSED"
    monkeypatch.setattr(
        qtc, "source_identity",
        lambda *_args, **_kwargs: {
            "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
            "commit": upgrade_plan["source_identity"]["commit"],
            "tree": upgrade_plan["source_identity"]["tree"], "dirty": False,
        })
    monkeypatch.setattr(enrollment, "_verify_protected_git_source",
                        lambda *args, **kwargs: None)
    assert enrollment.materialize_staged_source()["status"] == \
        "SOURCE_MATERIALIZATION_REUSED"


def test_upgrade_checkout_preserves_lineage_bound_intermediate_recovery_source(
        monkeypatch, tmp_path
):
    checkout = tmp_path / "qualification-workspace"
    checkout.mkdir(mode=0o700)
    replacement_checkout = tmp_path / "replacement-workspace"
    previous_tx = "a" * 64
    current_tx = "b" * 64
    failed_commit = "c" * 40
    failed_tree = "d" * 40
    new_commit = "1" * 40
    new_tree = "2" * 40
    identity = lambda commit, tree: {
        "repository": "https://github.com/" + qtc.REPOSITORY,
        "branch": qtc.BRANCH, "commit": commit, "tree": tree, "dirty": False,
    }
    monkeypatch.setattr(enrollment, "QUALIFICATION_CHECKOUT", checkout)
    monkeypatch.setattr(enrollment, "UPGRADE_TRANSACTION_ROOT", tmp_path / "transactions")
    monkeypatch.setattr(enrollment, "_read_c3_ledger_workspace",
                        lambda _policy: "a" * 64)
    monkeypatch.setattr(enrollment, "_upgrade_state_advance",
                        lambda state, *_args, **_kwargs: state)
    monkeypatch.setattr(
        enrollment.qtc, "source_identity",
        lambda path, **_kwargs: identity(failed_commit, failed_tree)
        if Path(path) == checkout or Path(path).name.startswith("qualification-workspace.previous-")
        else identity(new_commit, new_tree),
    )
    monkeypatch.setattr(
        enrollment, "_materialize_checkout",
        lambda _plan, _source: (replacement_checkout, "a" * 64),
    )
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "transaction_id": current_tx,
        "previous": {"source_commit": "e" * 40,
                      "source_tree": "f" * 40},
        "effects": ["replacement_source_materialized",
                     "enrollment_reconciliation_started"],
        "preserved_paths": [],
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
            "failed_transaction_id": previous_tx,
            "failed_package_identity": "3" * 64,
            "failed_plan_id": "4" * 64,
            "failed_source_commit": failed_commit,
            "failed_source_tree": failed_tree,
            "effective_publication_transaction_id": previous_tx,
            "effective_source_commit": failed_commit,
            "effective_source_tree": failed_tree,
            "enrollment_status": "ENROLLMENT_RECONCILIATION_REQUIRED",
            "failed_reason_codes": ["QTC_SLEEP_UNAVAILABLE"],
        },
    }
    (enrollment.UPGRADE_TRANSACTION_ROOT / previous_tx).mkdir(
        mode=0o700, parents=True,
    )
    old_qli = {
        "checkout": str(checkout), "executor_uid": os.getuid(),
        "workspace": "a" * 64,
    }
    result, workspace = enrollment._upgrade_checkout(
        {"plan_id": current_tx},
        identity(new_commit, new_tree), old_qli, state,
    )

    assert result == replacement_checkout
    assert workspace == "a" * 64
    backup = checkout.parent / (checkout.name + ".previous-" + current_tx[:16])
    assert backup.is_dir()
    assert str(backup) in state["preserved_paths"]


def test_checkout_conflict_recovery_requires_bound_checkpoint(monkeypatch, tmp_path):
    transaction_id = "a" * 64
    prior_transaction_id = "b" * 64
    transaction_root = tmp_path / "transactions"
    (transaction_root / transaction_id).mkdir(mode=0o700, parents=True)
    monkeypatch.setattr(enrollment, "UPGRADE_TRANSACTION_ROOT", transaction_root)
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "transaction_id": transaction_id,
        "reason_codes": ["QTC_UPGRADE_CHECKOUT_SOURCE_CONFLICT"],
        "production_access": False,
        "qualification_execution": "not_started",
        "replacement": {"package_identity": "c" * 64},
        "previous": {"package_identity": "d" * 64},
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
            "failed_transaction_id": prior_transaction_id,
            "effective_source_commit": "e" * 40,
            "effective_source_tree": "f" * 40,
        },
    }

    assert enrollment._checkout_conflict_state_is_bound(state)

    state["recovery"]["effective_source_tree"] = "not-a-tree"
    assert not enrollment._checkout_conflict_state_is_bound(state)


def test_containment_invocation_recovery_requires_exact_lineage(monkeypatch, tmp_path):
    transaction_id = "a" * 64
    failed_transaction_id = "b" * 64
    prior_transaction_id = "c" * 64
    transaction_root = tmp_path / "transactions"
    for transaction in (transaction_id, failed_transaction_id, prior_transaction_id):
        (transaction_root / transaction).mkdir(mode=0o700, parents=True)
    monkeypatch.setattr(enrollment, "UPGRADE_TRANSACTION_ROOT", transaction_root)
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "transaction_id": transaction_id,
        "reason_codes": [enrollment.LEGACY_CONTAINMENT_INVOCATION_FAILURE],
        "resumable": False,
        "production_access": False,
        "qualification_execution": "not_started",
        "replacement": {
            "package_identity": "d" * 64,
            "plan_id": transaction_id,
            "source_commit": "e" * 40,
            "source_tree": "f" * 40,
        },
        "previous": {"package_identity": "1" * 64},
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_CHECKOUT_CONFLICT_MODE,
            "failed_transaction_id": failed_transaction_id,
            "prior_recovery_transaction_id": prior_transaction_id,
        },
    }

    assert enrollment._containment_invocation_retry_state_is_bound(state)
    assert enrollment._recovery_checkpoint_kind(state) == \
        enrollment.UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE

    state["reason_codes"] = ["unknown-failure"]
    assert not enrollment._containment_invocation_retry_state_is_bound(state)

    state["reason_codes"] = [enrollment.CONTAINMENT_INVOCATION_FAILURE_CODE]
    assert enrollment._containment_invocation_retry_state_is_bound(state)
    (transaction_root / prior_transaction_id).rmdir()
    assert not enrollment._containment_invocation_retry_state_is_bound(state)


def test_legacy_qtc_sleep_checkpoint_is_exactly_bound():
    transaction_id = "a" * 64
    replacement = {
        "package_identity": "b" * 64,
        "plan_id": transaction_id,
        "plan_digest": "c" * 64,
        "bundle_digest": "d" * 64,
        "source_bundle_digest": "e" * 64,
        "source_commit": "f" * 40,
        "source_tree": "1" * 40,
        "upgrade_contract_digest": "2" * 64,
    }
    previous = {
        "package_identity": "3" * 64,
        "plan_id": "4" * 64,
        "plan_digest": "5" * 64,
        "bundle_digest": "6" * 64,
        "source_bundle_digest": "7" * 64,
        "source_commit": "8" * 40,
        "source_tree": "9" * 40,
        "publication_transaction_id": "0" * 64,
        "qli_policy_digest": "a" * 64,
        "qtc_policy_revision": "qtc-old",
        "owner_public_key": "p" * 64,
    }
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": ["QTC_SLEEP_UNAVAILABLE"],
        "resumable": False,
        "transaction_id": transaction_id,
        "previous": previous,
        "replacement": replacement,
        "effects": [
            "historical_installation_preserved",
            "replacement_publication_verified",
            "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
    }

    assert enrollment._legacy_qtc_sleep_retry_state_is_bound(state)
    assert enrollment._normal_operational_retry_state_is_bound(state)
    assert enrollment._recovery_checkpoint_kind(state) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE

    changed = dict(state)
    changed["reason_codes"] = ["QTC_UNKNOWN_FAILURE"]
    assert not enrollment._legacy_qtc_sleep_retry_state_is_bound(changed)


def test_source_contract_checkpoint_requires_complete_current_lineage():
    transaction_id = "a" * 64
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": [enrollment.LEGACY_SOURCE_CONTRACT_FAILURE_CODE],
        "resumable": False,
        "transaction_id": transaction_id,
        "replacement": {"package_identity": "b" * 64, "plan_id": "c" * 64},
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
            "failed_transaction_id": "d" * 64,
            "failed_package_identity": "e" * 64,
            "failed_plan_id": "f" * 64,
            "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
            "prior_recovery_transaction_id": "1" * 64,
            "prior_recovery_digest": "2" * 64,
        },
    }

    assert enrollment._recovery_checkpoint_kind(state) == \
        enrollment.UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
    assert enrollment._reconciliation_recovery_mode(state) is None

    with_operational_failure = dict(state)
    with_operational_failure["operational_failure"] = {
        "code": "P4_ANCHOR_UNAVAILABLE", "phase": "07_readiness", "attempt": 1,
    }
    assert enrollment._recovery_checkpoint_kind(with_operational_failure) is None

    missing_effect = dict(state)
    missing_effect["effects"] = list(state["effects"][:-1])
    assert enrollment._recovery_checkpoint_kind(missing_effect) is None

    repaired_service = dict(state)
    repaired_service["reason_codes"] = ["QTC_SERVICE_NOT_ACTIVE:fixed-unit"]
    repaired_service["operational_failure"] = {
        "code": "QTC_SERVICE_NOT_ACTIVE:fixed-unit",
        "phase": "07_readiness", "attempt": 1,
    }
    source_recovery = dict(state["recovery"])
    source_recovery["mode"] = enrollment.UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
    source_recovery["failed_reason_codes"] = [enrollment.SOURCE_CONTRACT_FAILURE_CODE]
    repaired_service["recovery"] = source_recovery
    assert enrollment._operational_retry_state_is_bound(repaired_service)
    assert enrollment._reconciliation_recovery_mode(repaired_service) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE

    reason_only = dict(state)
    reason_only.pop("recovery")
    assert enrollment._recovery_checkpoint_kind(reason_only) is None


def test_source_contract_recovery_binding_rechecks_current_effective_state(
    monkeypatch, tmp_path
):
    """Bind the actual failed-state shape before allowing a new package."""
    _configure_publication_fixture(monkeypatch, tmp_path)
    enrollment.UPGRADE_TRANSACTION_ROOT.mkdir(mode=0o700, parents=True)
    failed_transaction_id = "a" * 64
    prior_transaction_id = "d" * 64
    failed_plan = _fake_plan()
    failed_package = "b" * 64
    workspace = "f" * 64
    owner_public_key = "1" * 64
    old_recovery = {
        "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
        "failed_transaction_id": prior_transaction_id,
        "failed_package_identity": "e" * 64,
        "failed_plan_id": "2" * 64,
        "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "effective_c3_ledger_workspace": workspace,
        "prior_recovery_transaction_id": "3" * 64,
        "prior_recovery_digest": "4" * 64,
    }
    (enrollment.UPGRADE_TRANSACTION_ROOT / prior_transaction_id).mkdir(mode=0o700)
    current_previous = enrollment.UPGRADE_TRANSACTION_ROOT / failed_transaction_id / "previous"
    current_previous.mkdir(mode=0o700, parents=True)
    enrollment._write_json(
        current_previous / "recovery-checkpoint.json", old_recovery,
        owner=enrollment.PUBLISHER_OWNER, mode=0o600)

    staged = enrollment.PROTECTED_STAGED_SOURCE
    staged.mkdir(mode=0o700, parents=True)
    current_plan_digest = enrollment._plan_digest(failed_plan)
    failed = {
        "package_identity": failed_package,
        "plan_id": failed_plan["plan_id"],
        "plan_digest": current_plan_digest,
        "bundle_digest": p.digest(failed_plan["bundle"]),
        "source_bundle_digest": failed_plan["bundle"]["source_materialization"]["sha256"],
        "source_commit": failed_plan["source_identity"]["commit"],
        "source_tree": failed_plan["source_identity"]["tree"],
    }
    publication = {
        "transaction_id": failed_transaction_id,
        "package_identity": failed_package,
        "plan_id": failed_plan["plan_id"],
    }
    phases = {
        name: {"status": status}
        for name, status in (
            ("01_trust", "REUSED"), ("02_qli_policy", "REUSED"),
            ("03_containment", "REUSED"), ("04_identities", "REUSED"),
            ("05_custody", "REUSED"), ("06_delegation", "CREATED"),
            ("07_readiness", "BLOCKED"),
        )
    }
    phases["07_readiness"]["reason_codes"] = [enrollment.LEGACY_SOURCE_CONTRACT_FAILURE_CODE]
    enrollment_state = {
        "status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "plan_id": failed_plan["plan_id"],
        "upgrade_transaction_id": failed_transaction_id,
        "reason_codes": [enrollment.LEGACY_SOURCE_CONTRACT_FAILURE_CODE],
        "phases": phases,
        "production_access": False,
        "qualification_execution": "not_started",
    }
    qli_policy = {
        "source_head": failed["source_commit"],
        "source_tree": failed["source_tree"],
        "workspace": workspace,
        "c3": {"workspace": workspace},
        "anchor": {"workspace": workspace},
        "authority_epoch": "epoch",
        "delegation_revision": "delegation",
    }
    details = {
        "publication": publication,
        "plan": failed_plan,
        "manifest": {},
        "public_key": owner_public_key,
        "enrollment": enrollment_state,
        "qli_policy": qli_policy,
        "qli_digest": "5" * 64,
        "qtc_policy": {"policy_revision": "qtc"},
    }
    previous = {
        **failed,
        "enrollment_plan_id": failed_plan["plan_id"],
        "enrollment_status": enrollment_state["status"],
        "owner_public_key": owner_public_key,
    }
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": [enrollment.LEGACY_SOURCE_CONTRACT_FAILURE_CODE],
        "resumable": False,
        "transaction_id": failed_transaction_id,
        "previous": {},
        "replacement": failed,
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "preserved_paths": [],
        "production_access": False,
        "qualification_execution": "not_started",
        "recovery": old_recovery,
    }
    qtc_policy_path = qtc.POLICY_PATH
    qtc_policy_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    enrollment._write_json(qtc_policy_path, details["qtc_policy"], owner=os.getuid(), mode=0o644)
    monkeypatch.setattr(enrollment, "_historical_installation_binding",
                        lambda: (previous, details))
    monkeypatch.setattr(enrollment, "_read_c3_ledger_workspace",
                        lambda _policy: workspace)
    monkeypatch.setattr(
        qtc, "source_identity",
        lambda *_args, **_kwargs: {
            "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
            "commit": failed["source_commit"], "tree": failed["source_tree"],
            "dirty": False,
        })
    monkeypatch.setattr(enrollment, "_verify_protected_git_source", lambda *a, **k: None)

    replacement_plan = _fake_plan()
    replacement_source = dict(replacement_plan["source_identity"])
    replacement_source.update(commit="c" * 40, tree="d" * 40)
    replacement_plan["source_identity"] = replacement_source
    replacement_plan["bundle"]["source_identity"] = replacement_source
    replacement_plan["plan_id"] = enrollment._plan_identity(replacement_plan)

    _previous, bound = enrollment._source_contract_recovery_binding(
        replacement_plan, "9" * 64, state)
    recovery = bound["recovery"]
    assert recovery["mode"] == enrollment.UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
    assert recovery["failed_transaction_id"] == failed_transaction_id
    assert recovery["failed_package_identity"] == failed_package
    assert recovery["prior_recovery_transaction_id"] == prior_transaction_id
    assert recovery["effective_c3_ledger_workspace"] == workspace
    assert recovery["observed_failure"]["cause"]

    invalid = dict(state)
    invalid["effects"] = state["effects"][:-1]
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_RECOVERY_CHECKPOINT_INVALID"):
        enrollment._source_contract_recovery_binding(
            replacement_plan, "9" * 64, invalid)


def test_source_contract_recovery_exact_retry_reuses_authorization_and_effects(
        monkeypatch, tmp_path
):
    """Exercise source-contract recovery and exact retry through real entrypoints."""
    result, _package, _authorized, public_path, old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_protected_plan",
                        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    monkeypatch.setattr(enrollment, "_require_upgrade_publisher_context", lambda: None)
    upgrade_result, _upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)

    failed_transaction_id = "a" * 64
    prior_transaction_id = "d" * 64
    workspace = "f" * 64
    old_recovery = {
        "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
        "failed_transaction_id": prior_transaction_id,
        "failed_package_identity": "e" * 64,
        "failed_plan_id": "2" * 64,
        "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "effective_c3_ledger_workspace": workspace,
        "prior_recovery_transaction_id": "3" * 64,
        "prior_recovery_digest": "4" * 64,
    }
    (enrollment.UPGRADE_TRANSACTION_ROOT / prior_transaction_id).mkdir(
        mode=0o700, parents=True)
    current_previous = (enrollment.UPGRADE_TRANSACTION_ROOT /
                        failed_transaction_id / "previous")
    current_previous.mkdir(mode=0o700, parents=True)
    enrollment._write_json(
        current_previous / "recovery-checkpoint.json", old_recovery,
        owner=enrollment.PUBLISHER_OWNER, mode=0o600)

    failed = enrollment._upgrade_replacement_binding(
        old_plan, result["package_identity"], enrollment._upgrade_contract())
    publication = p.decode(enrollment.PUBLICATION_STATE.read_bytes())
    publication.update(transaction_id=failed_transaction_id,
                       package_identity=result["package_identity"],
                       plan_id=old_plan["plan_id"])
    phases = {
        name: {"status": status, "effects": [], "reason_codes": []}
        for name, status in (
            ("01_trust", "REUSED"), ("02_qli_policy", "REUSED"),
            ("03_containment", "REUSED"), ("04_identities", "REUSED"),
            ("05_custody", "REUSED"), ("06_delegation", "CREATED"),
            ("07_readiness", "BLOCKED"),
        )
    }
    phases["07_readiness"]["reason_codes"] = [
        enrollment.LEGACY_SOURCE_CONTRACT_FAILURE_CODE]
    enrollment_record = {
        "status": "ENROLLMENT_RECONCILIATION_REQUIRED",
        "plan_id": old_plan["plan_id"],
        "upgrade_transaction_id": failed_transaction_id,
        "reason_codes": [enrollment.LEGACY_SOURCE_CONTRACT_FAILURE_CODE],
        "phases": phases, "production_access": False,
        "qualification_execution": "not_started",
    }
    qli_policy = {
        "source_head": old_plan["source_identity"]["commit"],
        "source_tree": old_plan["source_identity"]["tree"],
        "workspace": workspace,
        "c3": {"workspace": workspace},
        "anchor": {"workspace": workspace},
        "authority_epoch": "epoch", "delegation_revision": "delegation",
    }
    qtc_policy = {"policy_revision": "qtc-fixture"}
    enrollment._write_json(qtc.POLICY_PATH, qtc_policy,
                           owner=enrollment.PUBLISHER_OWNER, mode=0o644)
    old_manifest = p.decode(enrollment.PROTECTED_STAGING_MANIFEST.read_bytes())
    owner_public_key = public_path.read_text(encoding="ascii").strip()
    previous = {
        **failed,
        "publication_transaction_id": failed_transaction_id,
        "publication_manifest_digest": p.digest(old_manifest),
        "enrollment_plan_id": old_plan["plan_id"],
        "enrollment_status": enrollment_record["status"],
        "qli_policy_digest": "5" * 64,
        "qli_policy_revision": "qli-fixture",
        "authority_epoch": "epoch", "delegation_revision": "delegation",
        "qtc_policy_revision": "qtc-fixture",
        "qtc_authority_epoch": "epoch", "qtc_delegation_revision": "delegation",
        "owner_key_id": enrollment.OWNER_APPROVAL_KEY_ID,
        "owner_public_key": owner_public_key,
    }
    details = {
        "publication": publication, "plan": old_plan,
        "manifest": old_manifest, "public_key": owner_public_key,
        "enrollment": enrollment_record, "qli_policy": qli_policy,
        "qli_digest": "5" * 64, "qtc_policy": qtc_policy,
    }
    state = {
        "schema_version": enrollment.UPGRADE_STATE_VERSION,
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "transaction_id": failed_transaction_id,
        "previous": {}, "replacement": failed,
        "preserved_paths": [],
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "reason_codes": [enrollment.LEGACY_SOURCE_CONTRACT_FAILURE_CODE],
        "production_access": False, "qualification_execution": "not_started",
        "sanitized": True, "resumable": False, "recovery": old_recovery,
    }
    enrollment._write_json(enrollment.ENROLLMENT_STATE, enrollment_record,
                           owner=enrollment.PUBLISHER_OWNER, mode=0o644)
    monkeypatch.setattr(enrollment, "_enrollment_state",
                        lambda: enrollment_record)
    enrollment._upgrade_state_write(state)
    enrollment.PROTECTED_STAGED_SOURCE.mkdir(mode=0o700, parents=True)
    (enrollment.PROTECTED_STAGED_SOURCE / ".git").mkdir(mode=0o700)
    monkeypatch.setattr(enrollment, "_historical_installation_binding",
                        lambda: (previous, details))
    monkeypatch.setattr(enrollment, "_read_c3_ledger_workspace",
                        lambda _policy: workspace)
    monkeypatch.setattr(
        qtc, "source_identity",
        lambda *_args, **_kwargs: {
            "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
            "commit": old_plan["source_identity"]["commit"],
            "tree": old_plan["source_identity"]["tree"], "dirty": False,
        })
    monkeypatch.setattr(enrollment, "_verify_protected_git_source",
                        lambda *args, **kwargs: None)

    authorized = enrollment.authorize_upgrade(
        upgrade_result["package_identity"], public_path, tmp_path / "owner.key")
    assert authorized["status"] == "OWNER_UPGRADE_AUTHORIZATION_PREPARED"
    assert authorized["recovery_transaction_id"] == failed_transaction_id
    published = enrollment.upgrade_approved_package(upgrade_result["package_identity"])
    assert published["status"] == "UPGRADE_PUBLICATION_PUBLISHED"

    def materialize_fixture(_bundle, destination, plan, *, owner):
        destination.mkdir(mode=0o700, parents=True)
        (destination / ".git").mkdir(mode=0o700)
        return {"status": "SOURCE_MATERIALIZATION_PUBLISHED",
                "source": plan["source_identity"], "owner": owner}

    monkeypatch.setattr(enrollment, "_materialize_git_bundle", materialize_fixture)
    monkeypatch.setattr(enrollment, "_ensure_upgrade_enrollment_entrypoint",
                        lambda *args, **kwargs: None)
    materialized = enrollment.materialize_staged_source()
    assert materialized["status"] == "SOURCE_MATERIALIZATION_PUBLISHED"
    state = p.decode(enrollment.UPGRADE_STATE.read_bytes())
    state["effects"] = sorted(set(state["effects"] + [
        "enrollment_reconciliation_started"]))
    enrollment._upgrade_state_write(state)
    failed_retry = enrollment._record_upgrade_failure(
        p.decode(enrollment.UPGRADE_STATE.read_bytes()),
        "P4_ANCHOR_UNAVAILABLE", phase="07_readiness")
    assert enrollment._reconciliation_recovery_mode(failed_retry) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE

    reused_authorization = enrollment.authorize_upgrade(
        upgrade_result["package_identity"], public_path,
        tmp_path / "not-read-on-exact-retry.key")
    assert reused_authorization["status"] == "OWNER_UPGRADE_AUTHORIZATION_REUSED"
    reused_publication = enrollment.upgrade_approved_package(
        upgrade_result["package_identity"])
    assert reused_publication["status"] == "UPGRADE_PUBLICATION_REUSED"
    monkeypatch.setattr(
        qtc, "source_identity",
        lambda *_args, **_kwargs: {
            "repository": qtc.REPOSITORY, "branch": qtc.BRANCH,
            "commit": upgrade_plan["source_identity"]["commit"],
            "tree": upgrade_plan["source_identity"]["tree"], "dirty": False,
        })
    reused_materialization = enrollment.materialize_staged_source()
    assert reused_materialization["status"] == "SOURCE_MATERIALIZATION_REUSED"
    final_state = p.decode(enrollment.UPGRADE_STATE.read_bytes())
    assert final_state["recovery"]["mode"] == \
        enrollment.UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
    assert final_state["operational_failure"]["code"] == "P4_ANCHOR_UNAVAILABLE"


def test_protected_staging_admits_only_bound_operational_retry_state():
    plan = {"plan_id": "c" * 64}
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "transaction_id": "a" * 64,
        "replacement": {"package_identity": "b" * 64,
                        "plan_id": plan["plan_id"]},
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
            "failed_transaction_id": "d" * 64,
            "failed_package_identity": "e" * 64,
            "failed_plan_id": "f" * 64,
            "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        },
    }

    assert enrollment._upgrade_staging_state_is_admissible(plan, state)

    reason_only = dict(state)
    reason_only.pop("transaction_id")
    reason_only.pop("replacement")
    assert not enrollment._upgrade_staging_state_is_admissible(plan, reason_only)

    wrong_plan = dict(state)
    wrong_plan["replacement"] = {"package_identity": "b" * 64,
                                  "plan_id": "9" * 64}
    assert not enrollment._upgrade_staging_state_is_admissible(plan, wrong_plan)


def test_operational_recovery_checkpoint_can_chain_after_service_recovery():
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "phase": "RECONCILIATION_REQUIRED",
        "reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "transaction_id": "a" * 64,
        "replacement": {"package_identity": "b" * 64, "plan_id": "c" * 64},
        "effects": [
            "failed_upgrade_preserved", "historical_installation_preserved",
            "replacement_publication_verified", "replacement_source_materialized",
            "enrollment_reconciliation_started",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
            "failed_transaction_id": "d" * 64,
            "failed_package_identity": "e" * 64,
            "failed_plan_id": "f" * 64,
            "failed_reason_codes": ["QTC_SERVICE_START_FAILED"],
            "prior_recovery_transaction_id": "g" * 64,
            "prior_recovery_digest": "1" * 64,
            "observed_failure": {"code": "QTC_SERVICE_NOT_ACTIVE:fixed"},
            "operational_failure": {
                "code": "QTC_SERVICE_NOT_ACTIVE:fixed",
                "phase": "07_readiness",
            },
        },
    }
    assert enrollment._recovery_checkpoint_kind(state) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE


def test_materialize_entrypoint_resumes_bound_p4_retry_without_new_signature(
    monkeypatch, tmp_path
):
    """Exercise the real materialization admission on a disposable upgrade."""
    result, _package, _authorized, public_path, _old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_protected_plan",
                        lambda: p.decode(enrollment.PROTECTED_PLAN.read_bytes()))
    monkeypatch.setattr(enrollment, "_require_upgrade_publisher_context", lambda: None)
    upgrade_result, _upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)
    enrollment.authorize_upgrade(
        upgrade_result["package_identity"], public_path, tmp_path / "owner.key")
    published = enrollment.upgrade_approved_package(upgrade_result["package_identity"])
    assert published["status"] == "UPGRADE_PUBLICATION_PUBLISHED"

    state = p.decode(enrollment.UPGRADE_STATE.read_bytes())
    state["effects"] = sorted(set(state["effects"] + [
        "failed_upgrade_preserved", "historical_installation_preserved",
        "replacement_publication_verified", "replacement_source_materialized",
        "enrollment_reconciliation_started",
    ]))
    state["recovery"] = {
        "mode": enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE,
        "failed_transaction_id": "a" * 64,
        "failed_package_identity": "b" * 64,
        "failed_plan_id": "c" * 64,
        "failed_reason_codes": ["QTC_SERVICE_START_FAILED"],
        "prior_recovery_transaction_id": "d" * 64,
        "prior_recovery_digest": "e" * 64,
        "observed_failure": {"code": "QTC_SERVICE_NOT_ACTIVE:fixed"},
        "operational_failure": {
            "code": "QTC_SERVICE_NOT_ACTIVE:fixed", "phase": "07_readiness",
        },
    }
    enrollment._upgrade_state_write(state)
    failed = enrollment._record_upgrade_failure(
        state, "P4_ANCHOR_UNAVAILABLE", phase="07_readiness")
    assert enrollment._reconciliation_recovery_mode(failed) == \
        enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE

    def materialize_fixture(_bundle, destination, plan, *, owner):
        destination.mkdir(mode=0o700, parents=True)
        (destination / ".git").mkdir(mode=0o700)
        return {"status": "SOURCE_MATERIALIZATION_PUBLISHED",
                "source": plan["source_identity"], "owner": owner}

    monkeypatch.setattr(enrollment, "_materialize_git_bundle", materialize_fixture)
    monkeypatch.setattr(enrollment, "_verify_protected_git_source", lambda *a, **k: None)
    monkeypatch.setattr(enrollment, "_ensure_upgrade_enrollment_entrypoint",
                        lambda *a, **k: None)
    materialized = enrollment.materialize_staged_source()
    assert materialized["status"] == "SOURCE_MATERIALIZATION_PUBLISHED"
    current = p.decode(enrollment.UPGRADE_STATE.read_bytes())
    assert current["status"] == "SOURCE_MATERIALIZED"
    assert current["transaction_id"] == state["transaction_id"]
    assert current["recovery"] == state["recovery"]
    assert current["replacement"]["plan_id"] == upgrade_plan["plan_id"]
    assert current["production_access"] is False
    assert current["qualification_execution"] == "not_started"


def test_current_operational_contract_declares_anchor_retry_and_preserves_history():
    current = enrollment._upgrade_contract()
    current_operational = next(
        item for item in current["recovery"]["supported_modes"]
        if item["mode"] == enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE)
    assert "P4_ANCHOR_UNAVAILABLE" in current_operational["trigger_reason_codes"]

    historical = enrollment._historical_operational_upgrade_contract()
    historical_operational = next(
        item for item in historical["recovery"]["supported_modes"]
        if item["mode"] == enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE)
    assert "P4_ANCHOR_UNAVAILABLE" not in historical_operational["trigger_reason_codes"]
    assert enrollment._upgrade_contract_compatible(
        historical, allow_historical=True)


def test_pre_sleep_contract_accepts_preserved_failed_upgrade_package():
    current = enrollment._upgrade_contract()
    preserved = dict(current)
    recovery = dict(current["recovery"])
    recovery["trigger_reason_codes"] = [
        reason for reason in recovery["trigger_reason_codes"]
        if reason != "QTC_SLEEP_UNAVAILABLE"
    ]
    recovery["supported_modes"] = [
        {
            **item,
            "trigger_reason_codes": [
                reason for reason in item["trigger_reason_codes"]
                if reason != "QTC_SLEEP_UNAVAILABLE"
            ],
        }
        if item["mode"] == enrollment.UPGRADE_RECOVERY_OPERATIONAL_MODE
        else item
        for item in recovery["supported_modes"]
    ]
    preserved["recovery"] = recovery

    assert preserved != current
    assert not enrollment._upgrade_contract_compatible(
        preserved, allow_historical=False)
    assert enrollment._upgrade_contract_compatible(
        preserved, allow_historical=True)
    assert enrollment._historical_pre_sleep_operational_upgrade_contract() == preserved


def test_upgrade_plan_digest_ignores_approval_status_transition():
    review_plan = {
        "plan_id": "a" * 64,
        "schema_version": "pocketlab-lite.qtc-enrollment-plan/v1",
        "owner_authorization": {"status": "OWNER_AUTHORIZATION_REQUIRED"},
        "scope": {"purpose": "qtc-existing-host-upgrade"},
    }
    approved_plan = {
        **review_plan,
        "owner_authorization": {"status": "OWNER_APPROVED"},
    }

    assert enrollment._plan_digest(review_plan) == \
        enrollment._plan_digest(approved_plan)
    assert review_plan["plan_id"] == approved_plan["plan_id"]


def test_private_directory_tree_keeps_nested_directory_custody(monkeypatch, tmp_path):
    monkeypatch.setattr(enrollment, "PUBLISHER_OWNER", os.getuid())
    root = tmp_path / "source"
    root.mkdir(mode=0o700)

    leaf = enrollment._ensure_private_directory_tree(
        root, Path("contracts/dev-storage"),
        code="QTC_PUBLISHER_SOURCE_CUSTODY_INVALID")

    assert leaf == root / "contracts/dev-storage"
    assert (leaf.stat().st_mode & 0o777) == 0o700
    assert ((root / "contracts").stat().st_mode & 0o777) == 0o700


def test_pre_source_contract_accepts_preserved_protected_input_package():
    current = enrollment._upgrade_contract()
    preserved = dict(current)
    recovery = dict(current["recovery"])
    recovery["trigger_reason_codes"] = [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
        "QTC_SERVICE_START_FAILED",
    ]
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] != enrollment.UPGRADE_RECOVERY_SOURCE_CONTRACT_MODE
    ]
    preserved["recovery"] = recovery

    assert preserved != current
    assert not enrollment._upgrade_contract_compatible(
        preserved, allow_historical=False)
    assert enrollment._upgrade_contract_compatible(
        preserved, allow_historical=True)
    assert enrollment._historical_pre_source_contract_upgrade_contract() == preserved


def test_upgrade_failure_record_preserves_recovery_lineage(monkeypatch, tmp_path):
    _configure_publication_fixture(monkeypatch, tmp_path)
    state = {
        "schema_version": enrollment.UPGRADE_STATE_VERSION,
        "transaction_id": "a" * 64, "status": "ENROLLMENT_RECONCILIATION",
        "phase": "ENROLLMENT_RECONCILIATION", "previous": {}, "replacement": {},
        "preserved_paths": [], "effects": [], "reason_codes": [],
        "recovery": {"mode": enrollment.UPGRADE_RECOVERY_SERVICE_START_MODE,
                     "failed_transaction_id": "b" * 64,
                     "failed_reason_codes": ["QTC_SERVICE_START_FAILED"]},
        "production_access": False, "qualification_execution": "not_started",
        "sanitized": True,
    }
    recorded = enrollment._record_upgrade_failure(
        state, "QTC_SERVICE_NOT_ACTIVE:pocketlab-qualification-signer.service",
        phase="07_readiness")
    assert recorded["recovery"] == state["recovery"]
    assert recorded["reason_codes"] == [
        "QTC_SERVICE_NOT_ACTIVE:pocketlab-qualification-signer.service"]
    assert recorded["operational_failure"]["attempt"] == 1
    assert enrollment._upgrade_state_read()["recovery"] == state["recovery"]


def test_upgrade_policy_keeps_preserved_c3_workspace(monkeypatch, tmp_path):
    plan = {"plan_id": "a" * 64,
            "bundle": {"file_digests": {
                "scripts/dev/lite/qualification_containment_launcher.py": "b" * 64}}}
    source = {"commit": "c" * 40, "tree": "d" * 40}
    old_workspace = "e" * 64
    old = {
        "runtime": {"baseline_sha": "f" * 40},
        "authority": {}, "c3": {"workspace": old_workspace},
        "anchor": {"workspace": old_workspace},
        "egress": {"allowed_hosts": [], "destination_bindings": {}},
    }
    monkeypatch.setattr(enrollment, "_digest_file", lambda *_args: "1" * 64)
    value = enrollment._upgrade_qli_policy(
        plan, source, tmp_path, "9" * 64, old)
    assert value["workspace"] == "9" * 64
    assert value["c3"]["workspace"] == "9" * 64
    assert value["anchor"]["workspace"] == "9" * 64


def test_c3_ledger_workspace_readback_is_custody_checked_and_read_only(
    monkeypatch, tmp_path
):
    state_root = tmp_path / "state"
    ledger_directory = state_root / "c3"
    ledger_directory.mkdir(mode=0o700, parents=True)
    ledger_path = ledger_directory / "anchor.sqlite3"
    connection = sqlite3.connect(ledger_path)
    try:
        connection.execute("CREATE TABLE identity (workspace TEXT NOT NULL)")
        connection.execute("INSERT INTO identity(workspace) VALUES (?)", ("a" * 64,))
        connection.commit()
    finally:
        connection.close()
    os.chmod(ledger_path, 0o600)
    monkeypatch.setattr(qtc, "STATE_ROOT", state_root)

    assert enrollment._read_c3_ledger_workspace({
        "c3": {"service_uid": os.getuid(), "ledger_path": str(ledger_path)}
    }) == "a" * 64

    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_C3_LEDGER_BINDING_INVALID"):
        enrollment._read_c3_ledger_workspace({
            "c3": {"service_uid": os.getuid(),
                   "ledger_path": str(tmp_path / "other.sqlite3")}
        })


def test_forward_recovery_rejects_unrecognized_failure(monkeypatch):
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "reason_codes": ["QTC_UNKNOWN_FAILURE"],
    }
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_RECOVERY_REASON_INVALID"):
        enrollment._forward_recovery_binding({}, "a" * 64, state)


def test_bootstrap_refresh_rejects_unknown_checkpoint_without_mutation(monkeypatch, tmp_path):
    _configure_publication_fixture(monkeypatch, tmp_path)
    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_PENDING_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_PUBLISHER_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT.mkdir(mode=0o700, parents=True)
    enrollment.UPGRADE_TRANSACTION_ROOT.mkdir(mode=0o700, parents=True)
    monkeypatch.setattr(enrollment, "_require_upgrade_bootstrap_context", lambda: False)
    state = enrollment._upgrade_state_new("a" * 64, {}, {"package_identity": "b" * 64})
    state.update(status="RECONCILIATION_REQUIRED", phase="RECONCILIATION_REQUIRED",
                 reason_codes=["QTC_UNKNOWN_FAILURE"])
    enrollment._upgrade_state_write(state)
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_BOOTSTRAP_CHECKPOINT_REQUIRED"):
        enrollment.refresh_upgrade_bootstrap("c" * 64)
    assert not enrollment.UPGRADE_BOOTSTRAP_STATE.exists()
    assert not list(enrollment.UPGRADE_PENDING_ROOT.iterdir())


def test_bootstrap_refresh_archives_failed_inputs_and_installs_pending_publisher(
    monkeypatch, tmp_path
):
    result, package, authorized, public_path, old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_require_upgrade_bootstrap_context", lambda: False)
    upgrade_result, upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)
    shutil.rmtree(enrollment.UPGRADE_INPUT_PACKAGE)
    shutil.rmtree(enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT)
    shutil.copytree(package, enrollment.UPGRADE_INPUT_PACKAGE)
    shutil.copytree(package / "bundle", enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT)
    shutil.copyfile(authorized, enrollment.UPGRADE_INPUT_MANIFEST)
    shutil.copyfile(public_path, enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_MANIFEST, 0o600)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)
    enrollment.UPGRADE_PENDING_ROOT.mkdir(mode=0o700, parents=True)
    shutil.copytree(upgrade_package, enrollment.UPGRADE_PENDING_PACKAGE)
    failed_replacement = enrollment._upgrade_replacement_binding(
        old_plan, result["package_identity"], enrollment._upgrade_contract())
    failed_state = enrollment._upgrade_state_new(
        old_plan["plan_id"], {}, failed_replacement)
    failed_state.update(status="RECONCILIATION_REQUIRED",
                        phase="RECONCILIATION_REQUIRED",
                        reason_codes=["QTC_POLICY_SIGNATURE_INVALID"],
                        effects=["replacement_publication_verified",
                                 "replacement_source_materialized",
                                 "enrollment_reconciliation_started"])
    enrollment._upgrade_state_write(failed_state)
    replacement_root = enrollment.UPGRADE_TRANSACTION_ROOT / old_plan["plan_id"] / "replacement"
    replacement_root.mkdir(mode=0o700, parents=True)
    enrollment._write_json(replacement_root / "plan.json", old_plan,
                           owner=enrollment.PUBLISHER_OWNER, mode=0o600)

    refreshed = enrollment.refresh_upgrade_bootstrap(upgrade_result["package_identity"])
    assert refreshed["status"] == "UPGRADE_BOOTSTRAP_REFRESHED"
    history = enrollment.UPGRADE_HISTORY_ROOT / old_plan["plan_id"]
    assert (history / "owner-review-package").is_dir()
    assert (history / "publisher-source").is_dir()
    assert (history / "authorized-upgrade-manifest.json").is_file()
    assert enrollment._package_identity_from_snapshot(
        enrollment._review_package_snapshot(
            enrollment.UPGRADE_INPUT_PACKAGE, require_digest=True,
            owner=enrollment.PUBLISHER_OWNER)) == upgrade_result["package_identity"]
    enrollment._verify_publisher_source(
        upgrade_plan, source_root=enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT)
    assert not enrollment.UPGRADE_PENDING_PACKAGE.exists()
    bootstrap_state = p.decode(enrollment.UPGRADE_BOOTSTRAP_STATE.read_bytes())
    assert bootstrap_state["status"] == "REFRESHED"
    assert bootstrap_state["replacement_package_identity"] == upgrade_result["package_identity"]


def test_bootstrap_refresh_rolls_over_later_admin_readback_checkpoint(
    monkeypatch, tmp_path
):
    current_contract = enrollment._upgrade_contract
    legacy_contract = enrollment._legacy_upgrade_contract()
    monkeypatch.setattr(enrollment, "_upgrade_contract", lambda: legacy_contract)
    result, package, authorized, public_path, old_plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(enrollment, "_upgrade_contract", current_contract)
    monkeypatch.setattr(enrollment, "_legacy_upgrade_contract",
                        lambda: legacy_contract)
    monkeypatch.setattr(enrollment, "_require_upgrade_bootstrap_context", lambda: False)
    upgrade_result, upgrade_package, upgrade_plan = _prepare_upgrade_package(
        monkeypatch, tmp_path)

    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    enrollment.UPGRADE_PUBLISHER_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.rmtree(enrollment.UPGRADE_INPUT_PACKAGE)
    shutil.rmtree(enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT)
    shutil.copytree(package, enrollment.UPGRADE_INPUT_PACKAGE)
    shutil.copytree(package / "bundle", enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT,
                    dirs_exist_ok=True)
    shutil.copyfile(authorized, enrollment.UPGRADE_INPUT_MANIFEST)
    shutil.copyfile(enrollment.OWNER_APPROVAL_PUBLIC_KEY_PATH,
                    enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_MANIFEST, 0o600)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)
    enrollment.UPGRADE_PENDING_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copytree(upgrade_package, enrollment.UPGRADE_PENDING_PACKAGE)

    failed_transaction_id = "f" * 64
    failed_replacement = enrollment._upgrade_replacement_binding(
        old_plan, result["package_identity"], enrollment._upgrade_contract())
    old_recovery = {
        "mode": enrollment.UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
        "failed_transaction_id": "a" * 64,
        "failed_package_identity": "1" * 64,
        "failed_plan_id": "2" * 64,
        "failed_reason_codes": ["QTC_POLICY_SIGNATURE_INVALID"],
    }
    failed_state = enrollment._upgrade_state_new(
        failed_transaction_id, {"historical": True}, failed_replacement,
        recovery=old_recovery)
    failed_state.update(
        status="RECONCILIATION_REQUIRED", phase="RECONCILIATION_REQUIRED",
        reason_codes=["P4_ANCHOR_UNAVAILABLE"],
        effects=["failed_upgrade_preserved", "historical_installation_preserved",
                 "replacement_publication_verified", "replacement_source_materialized",
                 "enrollment_reconciliation_started"],
    )
    enrollment._upgrade_state_write(failed_state)
    replacement_root = enrollment.UPGRADE_TRANSACTION_ROOT / failed_transaction_id / "replacement"
    replacement_root.mkdir(mode=0o700, parents=True)
    enrollment._write_json(replacement_root / "plan.json", old_plan,
                           owner=enrollment.PUBLISHER_OWNER, mode=0o600)
    publisher_digest = enrollment._publisher_source_digest(
        enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT)
    enrollment._write_json(enrollment.UPGRADE_BOOTSTRAP_STATE, {
        "schema_version": enrollment.UPGRADE_BOOTSTRAP_STATE_VERSION,
        "status": "REFRESHED", "failed_transaction_id": failed_transaction_id,
        "previous_package_identity": result["package_identity"],
        "replacement_package_identity": result["package_identity"],
        "previous_publisher_source_digest": publisher_digest,
        "replacement_publisher_source_digest": publisher_digest,
        "archived_paths": [], "production_access": False,
        "qualification_execution": "not_started", "sanitized": True,
    }, owner=enrollment.PUBLISHER_OWNER, mode=0o600)
    enrollment.UPGRADE_HISTORY_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(enrollment.UPGRADE_HISTORY_ROOT, 0o700)
    partial_history = enrollment.UPGRADE_HISTORY_ROOT / failed_transaction_id
    partial_history.mkdir(mode=0o700, parents=True)
    shutil.copyfile(enrollment.UPGRADE_BOOTSTRAP_STATE,
                    partial_history / "previous-bootstrap-state.json")
    os.chmod(partial_history / "previous-bootstrap-state.json", 0o600)
    refreshed = enrollment.refresh_upgrade_bootstrap(upgrade_result["package_identity"])
    assert refreshed["status"] == "UPGRADE_BOOTSTRAP_REFRESHED"
    history = enrollment.UPGRADE_HISTORY_ROOT / failed_transaction_id
    assert (history / "previous-bootstrap-state.json").is_file()
    assert (history / "owner-review-package").is_dir()
    assert (history / "publisher-source").is_dir()
    assert enrollment._package_identity_from_snapshot(
        enrollment._review_package_snapshot(
            enrollment.UPGRADE_INPUT_PACKAGE, require_digest=True,
            owner=enrollment.PUBLISHER_OWNER)) == upgrade_result["package_identity"]
    enrollment._verify_publisher_source(
        upgrade_plan, source_root=enrollment.UPGRADE_PUBLISHER_SOURCE_ROOT)
    assert not enrollment.UPGRADE_PENDING_PACKAGE.exists()


def test_reusable_bootstrap_archive_requires_exact_active_revision(
        monkeypatch, tmp_path
):
    result, package, _authorized, public_path, plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    archive = tmp_path / "bootstrap-revision"
    archive.mkdir(mode=0o700)
    archived_package = archive / "owner-review-package"
    archived_source = archive / "publisher-source"
    shutil.copytree(package, archived_package)
    shutil.copytree(package / "bundle", archived_source)
    shutil.copyfile(public_path, archive / "owner-approval.pub")
    for root, directories, files in os.walk(archive):
        os.chmod(root, 0o700)
        for name in files:
            os.chmod(Path(root) / name, 0o600)

    source_digest = enrollment._publisher_source_digest(archived_source)
    enrollment._validate_reusable_bootstrap_archive(
        archive, package_identity=result["package_identity"], plan=plan,
        publisher_source_digest=source_digest,
        owner_public_key=public_path.read_bytes())

    (archived_source / "scripts/fixed.py").write_text("tampered\n", encoding="utf-8")
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT"):
        enrollment._validate_reusable_bootstrap_archive(
            archive, package_identity=result["package_identity"], plan=plan,
            publisher_source_digest=source_digest,
            owner_public_key=public_path.read_bytes())


def test_partial_bootstrap_archive_resumes_only_exact_checkpoint(
        monkeypatch, tmp_path
):
    _configure_publication_fixture(monkeypatch, tmp_path)
    archive = tmp_path / "bootstrap-revision"
    archive.mkdir(mode=0o700)
    checkpoint = archive / "previous-bootstrap-state.json"
    checkpoint.write_bytes(b"durable bootstrap checkpoint")
    checkpoint.chmod(0o600)
    digest = enrollment._file_digest(checkpoint)

    assert enrollment._resume_partial_bootstrap_archive(
        archive, bootstrap_state_digest=digest)

    checkpoint.write_bytes(b"changed checkpoint")
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_BOOTSTRAP_HISTORY_CONFLICT"):
        enrollment._resume_partial_bootstrap_archive(
            archive, bootstrap_state_digest=digest)


def test_unactivated_bootstrap_replacement_binds_exact_failed_checkpoint(
        monkeypatch, tmp_path
):
    _configure_publication_fixture(monkeypatch, tmp_path)
    owner_key = enrollment.OWNER_APPROVAL_PUBLIC_KEY_PATH
    owner_key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    owner_key.write_text("a" * 64, encoding="ascii")
    owner_key.chmod(0o600)
    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copyfile(owner_key, enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)

    previous = {
        "package_identity": "1" * 64,
        "plan_id": "2" * 64,
        "plan_digest": "3" * 64,
        "bundle_digest": "4" * 64,
        "source_bundle_digest": "5" * 64,
        "source_commit": "6" * 40,
        "source_tree": "7" * 40,
        "publication_transaction_id": "8" * 64,
    }
    current_plan = _fake_plan()
    current_plan["scope"] = dict(current_plan["scope"])
    current_plan["scope"]["purpose"] = enrollment.EXISTING_HOST_UPGRADE_PURPOSE
    current_plan["scope"]["existing_installation"] = previous
    current_plan["plan_id"] = enrollment._plan_identity(current_plan)

    failed_transaction_id = "f" * 64
    failed_package_identity = "e" * 64
    failed = {
        "package_identity": failed_package_identity,
        "plan_id": failed_transaction_id,
        "plan_digest": "9" * 64,
        "bundle_digest": "a" * 64,
        "source_bundle_digest": "b" * 64,
        "source_commit": "c" * 40,
        "source_tree": "d" * 40,
    }
    state = enrollment._upgrade_state_new(
        failed_transaction_id, previous, failed)
    state.update(
        status="RECONCILIATION_REQUIRED", phase="RECONCILIATION_REQUIRED",
        effects=["historical_installation_preserved",
                 "replacement_publication_verified",
                 "replacement_source_materialized",
                 "enrollment_reconciliation_started"],
        production_access=False, qualification_execution="not_started",
    )
    state = enrollment._record_upgrade_failure(
        state, "P4_ANCHOR_UNAVAILABLE", phase="07_readiness")
    interrupted_upgrade = {
        "failed_transaction_id": failed_transaction_id,
        "failed_package_identity": failed_package_identity,
        "failed_plan_id": failed_transaction_id,
        "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "failed_phase": "07_readiness",
        "failed_state_digest": p.digest(state),
    }
    current_plan["scope"]["interrupted_upgrade"] = interrupted_upgrade

    monkeypatch.setattr(enrollment, "_upgrade_state_read", lambda: state)
    monkeypatch.setattr(
        enrollment, "_historical_installation_binding",
        lambda: (previous, {}),
    )
    monkeypatch.setattr(
        enrollment, "_load_review_package", lambda *_args, **_kwargs: {
            "plan": current_plan,
        })
    monkeypatch.setattr(enrollment, "_verify_publisher_source", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        enrollment, "_publisher_source_digest", lambda *args, **kwargs: "b" * 64)
    bootstrap_state = {
        "status": "REFRESHED",
        "failed_transaction_id": failed_transaction_id,
        "base_transaction_id": failed_transaction_id,
        "replacement_package_identity": "1" * 64,
        "replacement_publisher_source_digest": "b" * 64,
    }

    bound = enrollment._unactivated_upgrade_bootstrap_base(
        "1" * 64, {}, bootstrap_state)

    assert bound["transaction_id"] == failed_transaction_id
    assert bound["package_identity"] == "1" * 64
    assert bound["previous"] == previous
    assert bound["interrupted_upgrade"] == interrupted_upgrade


def test_unactivated_bootstrap_replacement_rolls_over_completed_checkpoint(
        monkeypatch, tmp_path
):
    _configure_publication_fixture(monkeypatch, tmp_path)
    owner_key = enrollment.OWNER_APPROVAL_PUBLIC_KEY_PATH
    owner_key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    owner_key.write_text("a" * 64, encoding="ascii")
    owner_key.chmod(0o600)
    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copyfile(owner_key, enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)

    previous = {
        "package_identity": "1" * 64,
        "plan_id": "2" * 64,
        "plan_digest": "3" * 64,
        "bundle_digest": "4" * 64,
        "source_bundle_digest": "5" * 64,
        "source_commit": "6" * 40,
        "source_tree": "7" * 40,
        "publication_transaction_id": "8" * 64,
    }
    current_plan = _fake_plan()
    current_plan["scope"] = dict(current_plan["scope"])
    current_plan["scope"]["purpose"] = enrollment.EXISTING_HOST_UPGRADE_PURPOSE
    current_plan["scope"]["existing_installation"] = previous
    current_plan["plan_id"] = enrollment._plan_identity(current_plan)

    transaction_id = "f" * 64
    current_state = enrollment._upgrade_state_new(
        transaction_id, previous, previous,
    )
    current_state.update(
        status="COMPLETED", phase="COMPLETED",
        effects=["replacement_publication_verified",
                 "replacement_source_materialized",
                 "trusted_software_upgrade_completed"],
        production_access=False, qualification_execution="not_started",
    )

    monkeypatch.setattr(enrollment, "_upgrade_state_read", lambda: current_state)
    monkeypatch.setattr(
        enrollment, "_publication_state_read",
        lambda: {"status": "PUBLISHED", "transaction_id": transaction_id,
                 "package_identity": previous["package_identity"]},
    )
    monkeypatch.setattr(
        enrollment, "_historical_installation_binding",
        lambda: (previous, {}),
    )
    monkeypatch.setattr(
        enrollment, "_load_review_package", lambda *_args, **_kwargs: {
            "plan": current_plan,
        })
    monkeypatch.setattr(enrollment, "_verify_publisher_source",
                        lambda *args, **kwargs: None)
    monkeypatch.setattr(enrollment, "_publisher_source_digest",
                        lambda *args, **kwargs: "b" * 64)
    bootstrap_state = {
        "status": "REFRESHED",
        "failed_transaction_id": transaction_id,
        "base_transaction_id": transaction_id,
        "previous_package_identity": previous["package_identity"],
        "replacement_package_identity": "9" * 64,
        "replacement_publisher_source_digest": "b" * 64,
    }

    bound = enrollment._unactivated_upgrade_bootstrap_base(
        "9" * 64, {}, bootstrap_state,
    )

    assert bound["transaction_id"] == transaction_id
    assert bound["package_identity"] == "9" * 64
    assert bound["previous"] == previous
    assert bound["interrupted_upgrade"] is None


def test_unactivated_bootstrap_replacement_rolls_over_safe_pre_enrollment_rollback(
        monkeypatch, tmp_path
):
    _configure_publication_fixture(monkeypatch, tmp_path)
    owner_key = enrollment.OWNER_APPROVAL_PUBLIC_KEY_PATH
    owner_key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    owner_key.write_text("a" * 64, encoding="ascii")
    owner_key.chmod(0o600)
    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copyfile(owner_key, enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)
    enrollment.UPGRADE_INPUT_MANIFEST.write_text("{}", encoding="ascii")
    os.chmod(enrollment.UPGRADE_INPUT_MANIFEST, 0o600)

    previous = {
        "package_identity": "1" * 64,
        "plan_id": "2" * 64,
        "plan_digest": "3" * 64,
        "bundle_digest": "4" * 64,
        "source_bundle_digest": "5" * 64,
        "source_commit": "6" * 40,
        "source_tree": "7" * 40,
        "publication_transaction_id": "8" * 64,
    }
    current_plan = _fake_plan()
    current_plan["scope"] = dict(current_plan["scope"])
    current_plan["scope"]["purpose"] = enrollment.EXISTING_HOST_UPGRADE_PURPOSE
    current_plan["scope"]["existing_installation"] = previous
    current_plan["plan_id"] = enrollment._plan_identity(current_plan)

    transaction_id = "f" * 64
    replacement = dict(previous)
    replacement.update(
        package_identity="9" * 64,
        plan_id=current_plan["plan_id"],
        plan_digest=enrollment._plan_digest(current_plan),
        bundle_digest=enrollment.p.digest(current_plan["bundle"]),
    )
    current_state = enrollment._upgrade_state_new(
        transaction_id, previous, replacement,
    )
    current_state.update(
        status="ROLLED_BACK", phase="ROLLED_BACK",
        effects=["historical_installation_preserved",
                 "replacement_publication_verified",
                 "replacement_source_materialized",
                 "approved_previous_publication_restored"],
        production_access=False, qualification_execution="not_started",
    )

    monkeypatch.setattr(enrollment, "_upgrade_state_read", lambda: current_state)
    monkeypatch.setattr(
        enrollment, "_publication_state_read",
        lambda: {"status": "PUBLISHED",
                 "transaction_id": previous["publication_transaction_id"],
                 "package_identity": previous["package_identity"]},
    )
    monkeypatch.setattr(
        enrollment, "_historical_installation_binding",
        lambda: (previous, {}),
    )
    monkeypatch.setattr(
        enrollment, "_load_review_package", lambda *_args, **_kwargs: {
            "plan": current_plan,
        })
    monkeypatch.setattr(enrollment, "_verify_publisher_source",
                        lambda *args, **kwargs: None)
    monkeypatch.setattr(enrollment, "_publisher_source_digest",
                        lambda *args, **kwargs: "b" * 64)
    monkeypatch.setattr(enrollment, "_read_fixed_json",
                        lambda *args, **kwargs: {})
    monkeypatch.setattr(
        enrollment, "_validate_staging_manifest",
        lambda *args, **kwargs: {"review_package_identity": "9" * 64},
    )
    bootstrap_state = {
        "status": "REFRESHED",
        "failed_transaction_id": previous["publication_transaction_id"],
        "base_transaction_id": previous["publication_transaction_id"],
        "previous_package_identity": previous["package_identity"],
        "replacement_package_identity": "9" * 64,
        "replacement_publisher_source_digest": "b" * 64,
    }

    bound = enrollment._unactivated_upgrade_bootstrap_base(
        "9" * 64, {}, bootstrap_state,
    )

    assert bound["transaction_id"] == previous["publication_transaction_id"]
    assert bound["package_identity"] == "9" * 64
    assert bound["previous"] == previous
    assert bound["interrupted_upgrade"] is None


def test_unactivated_bootstrap_replacement_rolls_over_successor_after_safe_pre_enrollment_rollback(
        monkeypatch, tmp_path
):
    """Allow a staged successor after a safe rollback, before new signing."""
    _configure_publication_fixture(monkeypatch, tmp_path)
    owner_key = enrollment.OWNER_APPROVAL_PUBLIC_KEY_PATH
    owner_key.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    owner_key.write_text("a" * 64, encoding="ascii")
    owner_key.chmod(0o600)
    enrollment.UPGRADE_INPUT_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    shutil.copyfile(owner_key, enrollment.UPGRADE_INPUT_PUBLIC_KEY)
    os.chmod(enrollment.UPGRADE_INPUT_PUBLIC_KEY, 0o600)
    enrollment.UPGRADE_INPUT_MANIFEST.write_text("{}", encoding="ascii")
    os.chmod(enrollment.UPGRADE_INPUT_MANIFEST, 0o600)

    previous = {
        "package_identity": "1" * 64,
        "plan_id": "2" * 64,
        "plan_digest": "3" * 64,
        "bundle_digest": "4" * 64,
        "source_bundle_digest": "5" * 64,
        "source_commit": "6" * 40,
        "source_tree": "7" * 40,
        "publication_transaction_id": "8" * 64,
    }
    failed_plan = _fake_plan()
    failed_plan["scope"] = dict(failed_plan["scope"])
    failed_plan["scope"]["purpose"] = enrollment.EXISTING_HOST_UPGRADE_PURPOSE
    failed_plan["scope"]["existing_installation"] = previous
    failed_plan["plan_id"] = enrollment._plan_identity(failed_plan)
    failed_replacement = dict(previous)
    failed_replacement.update(
        package_identity="9" * 64,
        plan_id=failed_plan["plan_id"],
        plan_digest=enrollment._plan_digest(failed_plan),
        bundle_digest=enrollment.p.digest(failed_plan["bundle"]),
    )
    transaction_id = "f" * 64
    current_state = enrollment._upgrade_state_new(
        transaction_id, previous, failed_replacement,
    )
    current_state.update(
        status="ROLLED_BACK", phase="ROLLED_BACK",
        effects=["historical_installation_preserved",
                 "replacement_publication_verified",
                 "replacement_source_materialized",
                 "approved_previous_publication_restored"],
        production_access=False, qualification_execution="not_started",
    )

    successor_plan = _fake_plan()
    successor_plan["scope"] = dict(successor_plan["scope"])
    successor_plan["scope"]["purpose"] = enrollment.EXISTING_HOST_UPGRADE_PURPOSE
    successor_plan["scope"]["existing_installation"] = previous
    successor_plan["source_identity"] = dict(successor_plan["source_identity"])
    successor_plan["source_identity"].update(commit="c" * 40, tree="d" * 40)
    successor_plan["plan_id"] = enrollment._plan_identity(successor_plan)

    monkeypatch.setattr(enrollment, "_upgrade_state_read", lambda: current_state)
    monkeypatch.setattr(
        enrollment, "_publication_state_read",
        lambda: {"status": "PUBLISHED",
                 "transaction_id": previous["publication_transaction_id"],
                 "package_identity": previous["package_identity"]},
    )
    monkeypatch.setattr(
        enrollment, "_historical_installation_binding",
        lambda: (previous, {}),
    )
    monkeypatch.setattr(
        enrollment, "_load_review_package", lambda *_args, **_kwargs: {
            "plan": successor_plan,
        })
    monkeypatch.setattr(enrollment, "_verify_publisher_source",
                        lambda *args, **kwargs: None)
    monkeypatch.setattr(enrollment, "_publisher_source_digest",
                        lambda *args, **kwargs: "b" * 64)
    monkeypatch.setattr(enrollment, "_read_fixed_json",
                        lambda *args, **kwargs: {})
    monkeypatch.setattr(
        enrollment, "_validate_staging_manifest",
        lambda *args, **kwargs: {"review_package_identity": "a" * 64},
    )
    bootstrap_state = {
        "status": "REFRESHED",
        "failed_transaction_id": previous["publication_transaction_id"],
        "base_transaction_id": previous["publication_transaction_id"],
        "previous_package_identity": failed_replacement["package_identity"],
        "replacement_package_identity": "a" * 64,
        "replacement_publisher_source_digest": "b" * 64,
        "transition_mode": "existing-host-upgrade",
    }

    bound = enrollment._rolled_back_upgrade_bootstrap_base(
        "a" * 64, {}, bootstrap_state, current_state,
    )

    assert bound["transaction_id"] == previous["publication_transaction_id"]
    assert bound["package_identity"] == "a" * 64
    assert bound["previous"] == previous
    assert bound["interrupted_upgrade"] is None


def test_safe_rolled_back_upgrade_replacement_requires_effective_previous_publication(
        monkeypatch
):
    previous = {
        "package_identity": "1" * 64,
        "plan_id": "2" * 64,
        "plan_digest": "3" * 64,
        "bundle_digest": "4" * 64,
        "publication_transaction_id": "5" * 64,
    }
    rolled_back = {
        "status": "ROLLED_BACK",
        "transaction_id": "6" * 64,
        "previous": previous,
        "replacement": {"package_identity": "7" * 64},
        "effects": [
            "historical_installation_preserved",
            "replacement_publication_verified",
            "replacement_source_materialized",
            "approved_previous_publication_restored",
        ],
        "production_access": False,
        "qualification_execution": "not_started",
    }
    monkeypatch.setattr(
        enrollment, "_publication_state_read",
        lambda: {"status": "PUBLISHED",
                 "transaction_id": previous["publication_transaction_id"],
                 "package_identity": previous["package_identity"],
                 "plan_id": previous["plan_id"],
                 "plan_digest": previous["plan_digest"],
                 "bundle_digest": previous["bundle_digest"]},
    )

    assert enrollment._safe_rolled_back_upgrade_replacement(
        rolled_back, previous, "8" * 64, "9" * 64)

    missing_effect = dict(rolled_back, effects=rolled_back["effects"][:-1])
    assert not enrollment._safe_rolled_back_upgrade_replacement(
        missing_effect, previous, "8" * 64, "9" * 64)

    mismatched_publication = dict(
        rolled_back,
        previous=dict(previous, package_identity="a" * 64),
    )
    assert not enrollment._safe_rolled_back_upgrade_replacement(
        mismatched_publication, previous, "8" * 64, "9" * 64)


def test_historical_service_start_contract_accepts_preserved_package_contract():
    current = enrollment._upgrade_contract()
    preserved = dict(current)
    recovery = dict(current["recovery"])
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] in {
            enrollment.UPGRADE_RECOVERY_POLICY_SIGNATURE_MODE,
            enrollment.UPGRADE_RECOVERY_ADMIN_READ_MODE,
            enrollment.UPGRADE_RECOVERY_SERVICE_START_MODE,
        }
    ]
    recovery["required_bindings"] = [
        item for item in recovery["required_bindings"]
        if item not in {"operational_failure", "attempt_history"}
    ]
    recovery["trigger_reason_codes"] = [
        "QTC_POLICY_SIGNATURE_INVALID", "P4_ANCHOR_UNAVAILABLE",
        "QTC_SERVICE_START_FAILED",
    ]
    preserved["recovery"] = recovery

    assert preserved != current
    assert not enrollment._upgrade_contract_compatible(
        preserved, allow_historical=False)
    assert enrollment._upgrade_contract_compatible(
        preserved, allow_historical=True)


def test_legacy_unit_transition_contract_accepts_preserved_package_contract():
    current = enrollment._upgrade_contract()
    preserved = enrollment._historical_unit_transition_upgrade_contract()

    assert preserved != current
    assert not enrollment._upgrade_contract_compatible(
        preserved, allow_historical=False)
    assert enrollment._upgrade_contract_compatible(
        preserved, allow_historical=True)


def test_pre_checkout_conflict_contract_accepts_preserved_package_contract():
    current = enrollment._upgrade_contract()
    preserved = enrollment._historical_pre_checkout_conflict_upgrade_contract()

    assert preserved != current
    assert not enrollment._upgrade_contract_compatible(
        preserved, allow_historical=False)
    assert enrollment._upgrade_contract_compatible(
        preserved, allow_historical=True)


def test_historical_contract_before_containment_recovery_remains_compatible():
    current = enrollment._upgrade_contract()
    preserved = p.decode(p.canonical(current))
    recovery = preserved["recovery"]
    recovery["trigger_reason_codes"].remove(
        enrollment.CONTAINMENT_INVOCATION_FAILURE_CODE)
    recovery["trigger_reason_codes"].remove(
        enrollment.CONTAINMENT_BINDING_FAILURE_CODE)
    recovery["supported_modes"] = [
        item for item in recovery["supported_modes"]
        if item["mode"] not in {
            enrollment.UPGRADE_RECOVERY_CONTAINMENT_INVOCATION_MODE,
            enrollment.UPGRADE_RECOVERY_CONTAINMENT_BINDING_MODE,
        }
    ]

    assert preserved != current
    assert not enrollment._upgrade_contract_compatible(
        preserved, allow_historical=False)
    assert enrollment._upgrade_contract_compatible(
        preserved, allow_historical=True)


def test_recovery_checkpoint_rejects_unpaired_mode_and_reason():
    state = {
        "status": "RECONCILIATION_REQUIRED",
        "reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "recovery": {
            "mode": enrollment.UPGRADE_RECOVERY_ADMIN_READ_MODE,
            "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        },
    }
    assert enrollment._recovery_checkpoint_kind(state) is None


def test_bootstrap_context_rejects_caller_selected_entrypoint(monkeypatch, tmp_path):
    _configure_publication_fixture(monkeypatch, tmp_path)
    monkeypatch.setattr(enrollment, "__file__", str(tmp_path / "arbitrary.py"))
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_UPGRADE_BOOTSTRAP_ENTRYPOINT_INVALID"):
        enrollment._require_upgrade_bootstrap_context()


def test_upgrade_requires_administrator_before_any_read_or_effect(monkeypatch, tmp_path):
    monkeypatch.setattr(enrollment.os, "geteuid", lambda: 1000)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_OWNER_ADMINISTRATOR_REQUIRED"):
        enrollment.upgrade_approved_package("a" * 64)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_OWNER_ADMINISTRATOR_REQUIRED"):
        enrollment.rollback_upgrade("a" * 64)
    assert not list(tmp_path.iterdir())


def test_publish_approved_package_requires_administrator_before_effects(monkeypatch, tmp_path):
    monkeypatch.setattr(enrollment.os, "geteuid", lambda: 1000)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_OWNER_ADMINISTRATOR_REQUIRED"):
        enrollment.publish_approved_package("a" * 64)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("mutation,reason", [
    ("unsigned", "QTC_TRUSTED_STAGING_MANIFEST_INVALID"),
    ("wrong-pin", "QTC_TRUSTED_STAGING_MANIFEST_INVALID"),
    ("changed-package", "QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID"),
    ("symlink", "QTC_REVIEW_PACKAGE_MEMBERSHIP_INVALID"),
    ("hardlink", "QTC_REVIEW_PACKAGE_METADATA_INVALID"),
])
def test_publish_approved_package_rejects_signed_fixture_tampering(
    monkeypatch, tmp_path, mutation, reason
):
    result, package, _authorized, _public_path, _plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    package_copy = enrollment.PUBLISHER_INPUT_PACKAGE
    if mutation == "unsigned":
        manifest = p.decode(enrollment.PUBLISHER_INPUT_MANIFEST.read_bytes())
        manifest["owner_approval"]["status"] = "OWNER_AUTHORIZATION_REQUIRED"
        enrollment.PUBLISHER_INPUT_MANIFEST.write_bytes(p.canonical(manifest))
    elif mutation == "wrong-pin":
        enrollment.PUBLISHER_INPUT_PUBLIC_KEY.write_text("f" * 64, encoding="ascii")
    elif mutation == "changed-package":
        (package_copy / "owner-procedure.md").write_bytes(b"changed")
    elif mutation == "symlink":
        member = package_copy / "package-manifest.json"
        member.unlink()
        member.symlink_to(package_copy / "proposed-plan.json")
    else:
        member = package_copy / "owner-procedure.md"
        member.unlink()
        os.link(package_copy / "proposed-plan.json", member)
    with pytest.raises(enrollment.EnrollmentError, match=reason):
        enrollment.publish_approved_package(result["package_identity"])
    assert not enrollment.PROTECTED_PLAN.exists()
    assert not enrollment.PUBLICATION_STATE.exists()


def test_publish_approved_package_rejects_status_only_plan_and_stale_prerequisite(
    monkeypatch, tmp_path
):
    result, _package, _authorized, _public_path, plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    proposed = p.decode(p.canonical(plan))
    proposed["owner_authorization"]["status"] = "OWNER_APPROVED"
    with pytest.raises(enrollment.EnrollmentError, match="QTC_APPROVED_PLAN_BINDING_INVALID"):
        enrollment._derive_approved_plan(proposed)
    assert not enrollment.PROTECTED_PLAN.exists()
    assert result["package_identity"]


def test_publish_approved_package_rejects_missing_native_prerequisite_and_conflict(
    monkeypatch, tmp_path
):
    result, _package, _authorized, _public_path, _plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    missing = _fixture_native_prerequisites()
    missing[0].update({"status": "missing", "reason": "DEPENDENCY_NOT_INSTALLED",
                       "resolved_path": None, "sha256": None, "chain": []})
    monkeypatch.setattr(qtc, "_native_prerequisites", lambda: missing)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_NATIVE_PREREQUISITE_CHANGED"):
        enrollment.publish_approved_package(result["package_identity"])
    monkeypatch.setattr(qtc, "_native_prerequisites", _fixture_native_prerequisites)
    enrollment.PROTECTED_PLAN.parent.mkdir(parents=True, exist_ok=True)
    enrollment.PROTECTED_PLAN.write_bytes(b"existing")
    os.chmod(enrollment.PROTECTED_PLAN, 0o600)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_PUBLICATION_PROTECTED_STATE_CONFLICT"):
        enrollment.publish_approved_package(result["package_identity"])


def test_publish_approved_package_rejects_mutated_helper_custody_and_import_environment(
    monkeypatch, tmp_path
):
    real_context = enrollment._require_publisher_context
    result, _package, _authorized, _public_path, _plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    helper = enrollment.PUBLISHER_SOURCE_ROOT / "scripts/fixed.py"
    os.chmod(helper, 0o644)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_PUBLISHER_SOURCE_CUSTODY_INVALID"):
        enrollment.publish_approved_package(result["package_identity"])

    monkeypatch.setattr(enrollment, "_require_publisher_context", real_context)
    monkeypatch.setattr(enrollment, "PUBLISHER_ENTRYPOINT", Path(enrollment.__file__).resolve())
    monkeypatch.setenv("PYTHONPATH", "/untrusted/import/path")
    with pytest.raises(enrollment.EnrollmentError, match="QTC_TRUSTED_ENVIRONMENT_REQUIRED"):
        real_context()


def test_interrupted_publication_is_preserved_and_cannot_advance(
    monkeypatch, tmp_path
):
    result, _package, _authorized, _public_path, _plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    def interrupt(*_args, **_kwargs):
        raise enrollment.EnrollmentError("QTC_FIXTURE_INTERRUPTION")
    monkeypatch.setattr(enrollment, "_publish_file", interrupt)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_FIXTURE_INTERRUPTION"):
        enrollment.publish_approved_package(result["package_identity"])
    state = p.decode(enrollment.PUBLICATION_STATE.read_bytes())
    assert state["status"] == "RECONCILIATION_REQUIRED"
    assert enrollment.PROTECTED_PLAN.exists()
    assert not enrollment.PROTECTED_SOURCE_MATERIALIZATION.exists()
    with pytest.raises(enrollment.EnrollmentError,
                       match="QTC_PUBLICATION_RECONCILIATION_REQUIRED"):
        enrollment.publish_approved_package(result["package_identity"])
    with pytest.raises(enrollment.EnrollmentError, match="QTC_PUBLICATION_NOT_READY"):
        enrollment.materialize_staged_source()


def test_publish_command_rejects_caller_selected_inputs(monkeypatch, capsys):
    monkeypatch.setattr(enrollment, "publish_approved_package",
                        lambda _digest: pytest.fail("publisher must not run"))
    result = enrollment.main([
        "publish-approved-package", "--expected-package-digest", "a" * 64,
        "--output", "/tmp/arbitrary-destination",
        "--package", "/tmp/arbitrary-package",
    ])
    assert result == 2
    assert "QTC_PUBLICATION_ARGUMENTS_INVALID" in capsys.readouterr().out


def test_publication_guard_requires_completed_state_before_materialization(
    monkeypatch, tmp_path
):
    result, _package, _authorized, _public_path, _plan = \
        _signed_publication_fixture(monkeypatch, tmp_path)
    with pytest.raises(enrollment.EnrollmentError, match="QTC_PUBLICATION_NOT_READY"):
        enrollment.materialize_staged_source()
    assert result["status"] == "REVIEW_PACKAGE_PREPARED"


def test_review_package_contains_exact_bundle_and_digest_bound_owner_template(
    monkeypatch, tmp_path
):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / "scripts/fixed.py").write_text("fixed\n", encoding="utf-8")
    monkeypatch.setattr(qtc, "REQUIRED_BUNDLE_FILES", ("scripts/fixed.py",))
    plan = _fake_plan()
    plan["bundle"]["file_digests"]["scripts/fixed.py"] = enrollment._file_digest(
        repo / "scripts/fixed.py")
    plan["bundle"]["file_metadata"]["scripts/fixed.py"]["sha256"] = \
        plan["bundle"]["file_digests"]["scripts/fixed.py"]
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: plan)
    monkeypatch.setattr(enrollment, "_git_bundle", _fake_bundle_writer)
    package_parent = Path("/tmp")
    package = package_parent / f"pocketlab-qtc-fixture-{os.getpid()}"
    if package.exists():
        pytest.fail("fixture package collision")
    try:
        result = enrollment.prepare_review_package(repo, package)
        assert result["status"] == "REVIEW_PACKAGE_PREPARED"
        assert (package / "bundle/scripts/fixed.py").read_text() == "fixed\n"
        assert (package / "owner-approval-template.json").exists()
        assert (package / "dependency-inventory.json").exists()
        assert "NOT AN AUTHORIZATION" in (package / "owner-procedure.md").read_text()
        staging = p.decode((package / "proposed-staging-manifest.json").read_bytes())
        assert staging["owner_reviewed"] is False
        assert staging["owner_approval"]["status"] == "OWNER_AUTHORIZATION_REQUIRED"
        assert staging["owner_approval"]["manifest_digest"] == p.digest(
            {**{key: value for key, value in staging.items() if key != "owner_approval"},
             "owner_reviewed": False})
    finally:
        if package.exists():
            import shutil
            shutil.rmtree(package)


def test_owner_procedure_dispatches_fresh_stage_zero_lifecycle():
    plan = _fake_plan()
    plan["scope"]["purpose"] = "qtc-stage-zero-enrollment"

    procedure = enrollment._owner_procedure(plan, "/tmp/fresh-owner-review-package")

    assert "fresh Dev/Test enrollment" in procedure
    assert "initialize:repository-p3-evidence" in procedure
    assert "task lite:dev:qualification:p5:fresh-prepare" in procedure
    assert "qualification_p5_authorization.py" in procedure
    assert "task lite:dev:qualification:p5:qualify" in procedure
    assert "authorize-review" in procedure
    assert 'sudo test -f "$OWNER_PRIVATE_KEY"' in procedure
    assert 'sudo test -f "$OWNER_PUBLIC_KEY"' in procedure
    assert 'sudo env -i PATH=/usr/bin:/bin LANG=C LC_ALL=C' in procedure
    assert '"$OWNER_PACKAGE/digests.json"' in procedure
    assert "authorize-upgrade" not in procedure
    assert "upgrade-approved-package" not in procedure
    assert "publisher-upgrade" not in procedure


def test_owner_procedure_retains_upgrade_lifecycle_for_occupied_host_plans():
    procedure = enrollment._owner_procedure(_fake_plan(), "/tmp/occupied-owner-review-package")

    assert "trusted software upgrade" in procedure
    assert "authorize-upgrade" in procedure
    assert "upgrade-approved-package" in procedure
    assert "publisher-upgrade" in procedure


def test_existing_host_upgrade_plan_binds_completed_predecessor_and_executor(
    monkeypatch, tmp_path
):
    current_plan = _fake_plan()
    current_plan["first_enrollment"] = {"executor_uid": 1000}
    current_plan["plan_id"] = enrollment._plan_identity(current_plan)
    previous = {
        "package_identity": "1" * 64,
        "plan_id": current_plan["plan_id"],
        "plan_digest": enrollment._plan_digest(current_plan),
        "bundle_digest": p.digest(current_plan["bundle"]),
        "source_bundle_digest": current_plan["bundle"]["source_materialization"]["sha256"],
        "source_commit": current_plan["source_identity"]["commit"],
        "source_tree": current_plan["source_identity"]["tree"],
    }
    monkeypatch.setattr(
        enrollment, "_historical_installation_binding",
        lambda: (previous, {"plan": current_plan}),
    )
    monkeypatch.setattr(enrollment, "_upgrade_state_read", lambda: None)
    calls = {}
    replacement = _fake_plan()

    def _replacement_plan(_root, **kwargs):
        calls.update(kwargs)
        replacement["first_enrollment"] = {"executor_uid": kwargs["executor_uid"]}
        return replacement

    monkeypatch.setattr(enrollment, "_plan_body", _replacement_plan)
    (tmp_path / "repo").mkdir()
    output = tmp_path / "reviewed-source.bundle"
    plan = enrollment._upgrade_plan_body(tmp_path / "repo",
                                         source_materialization_output=output)

    assert plan["scope"]["purpose"] == enrollment.EXISTING_HOST_UPGRADE_PURPOSE
    assert plan["scope"]["existing_installation"] == previous
    assert plan["scope"]["previous_plan_id"] == current_plan["plan_id"]
    assert plan["scope"]["previous_source_identity"] == current_plan["source_identity"]
    assert plan["first_enrollment"]["executor_uid"] == 1000
    assert calls["executor_uid"] == 1000
    assert plan["plan_id"] == enrollment._plan_identity(plan)


def test_existing_host_upgrade_plan_binds_normal_failed_transaction(
        monkeypatch, tmp_path
):
    current_plan = _fake_plan()
    current_plan["first_enrollment"] = {"executor_uid": 1000}
    current_plan["plan_id"] = enrollment._plan_identity(current_plan)
    previous = {
        "package_identity": "1" * 64,
        "plan_id": current_plan["plan_id"],
        "plan_digest": enrollment._plan_digest(current_plan),
        "bundle_digest": p.digest(current_plan["bundle"]),
        "source_bundle_digest": current_plan["bundle"]["source_materialization"]["sha256"],
        "source_commit": current_plan["source_identity"]["commit"],
        "source_tree": current_plan["source_identity"]["tree"],
        "publication_transaction_id": "2" * 64,
    }
    replacement = enrollment._upgrade_replacement_binding(
        current_plan, previous["package_identity"], enrollment._upgrade_contract())
    failure = {"code": "P4_ANCHOR_UNAVAILABLE", "phase": "07_readiness",
               "attempt": 1, "recorded_at": "fixture", "resumable": True}
    state = {
        "schema_version": enrollment.UPGRADE_STATE_VERSION,
        "status": "RECONCILIATION_REQUIRED", "phase": "RECONCILIATION_REQUIRED",
        "transaction_id": current_plan["plan_id"], "previous": previous,
        "replacement": replacement, "preserved_paths": [],
        "effects": ["historical_installation_preserved",
                     "replacement_publication_verified",
                     "replacement_source_materialized",
                     "enrollment_reconciliation_started"],
        "reason_codes": [failure["code"]], "operational_failure": failure,
        "attempt_history": [failure], "resumable": True,
        "production_access": False, "qualification_execution": "not_started",
        "sanitized": True,
    }
    monkeypatch.setattr(
        enrollment, "_historical_installation_binding",
        lambda: (previous, {"plan": current_plan}),
    )
    monkeypatch.setattr(enrollment, "_upgrade_state_read", lambda: state)
    replacement_plan = _fake_plan()
    replacement_plan["first_enrollment"] = {"executor_uid": 1000}
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: replacement_plan)
    (tmp_path / "repo").mkdir()
    plan = enrollment._upgrade_plan_body(tmp_path / "repo")

    assert plan["scope"]["purpose"] == enrollment.EXISTING_HOST_UPGRADE_PURPOSE
    assert plan["scope"]["interrupted_upgrade"] == {
        "failed_transaction_id": state["transaction_id"],
        "failed_package_identity": replacement["package_identity"],
        "failed_plan_id": replacement["plan_id"],
        "failed_reason_codes": ["P4_ANCHOR_UNAVAILABLE"],
        "failed_phase": "07_readiness",
        "failed_state_digest": p.digest(state),
    }
    assert plan["plan_id"] == enrollment._plan_identity(plan)


def test_fixed_owner_helper_signs_template_and_rejects_changed_template(
    monkeypatch, tmp_path
):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / "scripts/fixed.py").write_text("fixed\n", encoding="utf-8")
    monkeypatch.setattr(qtc, "REQUIRED_BUNDLE_FILES", ("scripts/fixed.py",))
    plan = _fake_plan()
    plan["bundle"]["file_digests"]["scripts/fixed.py"] = enrollment._file_digest(
        repo / "scripts/fixed.py")
    plan["bundle"]["file_metadata"]["scripts/fixed.py"]["sha256"] = \
        plan["bundle"]["file_digests"]["scripts/fixed.py"]
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: plan)
    monkeypatch.setattr(enrollment, "_git_bundle", _fake_bundle_writer)
    package = Path("/tmp") / f"pocketlab-qtc-owner-{os.getpid()}"
    if package.exists():
        pytest.fail("fixture package collision")
    private_path = tmp_path / "owner.key"
    public_path = tmp_path / "owner.pub"
    output = tmp_path / "authorized-staging-manifest.json"
    try:
        result = enrollment.prepare_review_package(repo, package)
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat
        key = Ed25519PrivateKey.generate()
        private_path.write_bytes(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
        os.chmod(private_path, 0o600)
        public_path.write_text(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                               encoding="ascii")
        os.chmod(public_path, 0o600)
        approved = enrollment.authorize_review(
            package, result["package_identity"], public_path, private_path, output)
        assert approved["status"] == "OWNER_APPROVAL_PREPARED"
        manifest = p.decode(output.read_bytes())
        assert manifest["owner_reviewed"] is True
        assert manifest["owner_approval"]["status"] == "OWNER_APPROVED"
        assert manifest["owner_approval"]["expires_at"]
        qtc._verify_signature(manifest["owner_approval"],
                              public_path.read_text(encoding="ascii"),
                              code="fixture")

        changed = p.decode((package / "proposed-staging-manifest.json").read_bytes())
        changed["file_digests"]["scripts/fixed.py"] = "f" * 64
        (package / "proposed-staging-manifest.json").write_bytes(p.canonical(changed))
        with pytest.raises(enrollment.EnrollmentError, match="QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID"):
            enrollment.authorize_review(package, result["package_identity"], public_path, private_path,
                                        tmp_path / "changed.json")

        import shutil
        shutil.rmtree(package)
        fresh = enrollment.prepare_review_package(repo, package)
        bundle_file = package / "bundle/scripts/fixed.py"
        bundle_file.write_bytes(bundle_file.read_bytes() + b"changed\n")
        with pytest.raises(enrollment.EnrollmentError, match="QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID"):
            enrollment.authorize_review(package, fresh["package_identity"], public_path, private_path,
                                        tmp_path / "changed-bundle.json")

        shutil.rmtree(package)
        fresh = enrollment.prepare_review_package(repo, package)
        dependency_path = package / "dependency-inventory.json"
        dependency = p.decode(dependency_path.read_bytes())
        dependency["architecture"] = "changed"
        dependency_path.write_bytes(p.canonical(dependency))
        with pytest.raises(enrollment.EnrollmentError, match="QTC_REVIEW_PACKAGE_EXPECTED_IDENTITY_INVALID"):
            enrollment.authorize_review(package, fresh["package_identity"], public_path, private_path,
                                        tmp_path / "changed-dependency.json")
    finally:
        if package.exists():
            import shutil
            shutil.rmtree(package)


def test_exact_git_bundle_materialization_binds_commit_tree_and_safe_config(tmp_path):
    repo = tmp_path / "source"
    repo.mkdir()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": os.devnull}
    subprocess.run(["git", "init", "--quiet", "--initial-branch", qtc.BRANCH, str(repo)],
                   check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "fixture@example.invalid"],
                   check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "Fixture"],
                   check=True, env=env)
    (repo / "tracked.txt").write_text("exact\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "tracked.txt"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "commit", "--quiet", "-m", "fixture"],
                   check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin",
                    "https://github.com/" + qtc.REPOSITORY], check=True, env=env)
    source = qtc.source_identity(repo)
    plan = _fake_plan()
    plan["source_identity"] = source
    plan["bundle"]["source_identity"] = source
    plan["bundle"]["source_materialization"] = {}
    bundle = tmp_path / "reviewed-source.bundle"
    materialization = enrollment._git_bundle(repo, bundle)
    plan["bundle"]["source_materialization"] = materialization
    plan["plan_id"] = enrollment._plan_identity(plan)
    destination = tmp_path / "materialized"
    result = enrollment._materialize_git_bundle(bundle, destination, plan, owner=os.geteuid())
    assert result["status"] == "SOURCE_MATERIALIZED"
    observed = qtc.source_identity(destination)
    assert {key: observed[key] for key in ("repository", "branch", "commit", "tree", "dirty")} == source
    config = subprocess.run(["git", "-C", str(destination), "config", "--local",
                             "--get", "core.hooksPath"], check=True, env=env,
                            stdout=subprocess.PIPE, text=True).stdout.strip()
    assert config == "/dev/null"
    changed = tmp_path / "changed.bundle"
    changed.write_bytes(bundle.read_bytes() + b"changed")
    with pytest.raises(enrollment.EnrollmentError, match="QTC_SOURCE_MATERIALIZATION_INVALID"):
        enrollment._materialize_git_bundle(changed, tmp_path / "changed-materialized", plan,
                                           owner=os.geteuid())


def test_owner_helper_rejects_linked_and_writable_package_custody(monkeypatch, tmp_path):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / "scripts/fixed.py").write_text("fixed\n", encoding="utf-8")
    monkeypatch.setattr(qtc, "REQUIRED_BUNDLE_FILES", ("scripts/fixed.py",))
    plan = _fake_plan()
    plan["bundle"]["file_digests"]["scripts/fixed.py"] = enrollment._file_digest(
        repo / "scripts/fixed.py")
    plan["bundle"]["file_metadata"]["scripts/fixed.py"]["sha256"] = \
        plan["bundle"]["file_digests"]["scripts/fixed.py"]
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: plan)
    monkeypatch.setattr(enrollment, "_git_bundle", _fake_bundle_writer)
    package = tmp_path / "package"
    try:
        result = enrollment.prepare_review_package(repo, package)
        member = package / "package-manifest.json"
        member.unlink()
        member.symlink_to(package / "proposed-plan.json")
        with pytest.raises(enrollment.EnrollmentError,
                           match="QTC_REVIEW_PACKAGE_MEMBERSHIP_INVALID"):
            enrollment.authorize_review(package, result["package_identity"],
                                        tmp_path / "missing.pub", tmp_path / "missing.key",
                                        tmp_path / "approval.json")

        import shutil
        shutil.rmtree(package)
        result = enrollment.prepare_review_package(repo, package)
        os.link(package / "owner-procedure.md", tmp_path / "hardlink.md")
        with pytest.raises(enrollment.EnrollmentError,
                           match="QTC_REVIEW_PACKAGE_METADATA_INVALID"):
            enrollment.authorize_review(package, result["package_identity"],
                                        tmp_path / "missing.pub", tmp_path / "missing.key",
                                        tmp_path / "approval-hardlink.json")
        (tmp_path / "hardlink.md").unlink()

        shutil.rmtree(package)
        unsafe_parent = tmp_path / "unsafe-parent"
        unsafe_parent.mkdir()
        os.chmod(unsafe_parent, 0o777)
        unsafe_package = unsafe_parent / "package"
        with pytest.raises(enrollment.EnrollmentError,
                           match="QTC_CUSTODY_ANCESTOR_INVALID"):
            enrollment.prepare_review_package(repo, unsafe_package)
    finally:
        import shutil
        if (tmp_path / "hardlink.md").exists():
            (tmp_path / "hardlink.md").unlink()
        unsafe_parent = tmp_path / "unsafe-parent"
        if unsafe_parent.exists():
            os.chmod(unsafe_parent, 0o700)
        if package.exists():
            shutil.rmtree(package)
        if unsafe_parent.exists():
            shutil.rmtree(unsafe_parent)


def test_owner_helper_rejects_prerequisite_blocked_package_before_key_access(
    monkeypatch, tmp_path
):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "scripts").mkdir()
    (repo / "scripts/fixed.py").write_text("fixed\n", encoding="utf-8")
    monkeypatch.setattr(qtc, "REQUIRED_BUNDLE_FILES", ("scripts/fixed.py",))
    missing = _fixture_native_prerequisites()
    missing[3].update({"status": "missing", "reason": "DEPENDENCY_NOT_INSTALLED",
                       "resolved_path": None, "sha256": None, "chain": []})
    monkeypatch.setattr(qtc, "_native_prerequisites", lambda: missing)
    plan = _fake_plan()
    plan["bundle"]["file_digests"]["scripts/fixed.py"] = enrollment._file_digest(
        repo / "scripts/fixed.py")
    plan["bundle"]["file_metadata"]["scripts/fixed.py"]["sha256"] = \
        plan["bundle"]["file_digests"]["scripts/fixed.py"]
    monkeypatch.setattr(enrollment, "_plan_body", lambda _root, **_kwargs: plan)
    monkeypatch.setattr(enrollment, "_git_bundle", _fake_bundle_writer)
    package = tmp_path / "blocked-package"
    try:
        result = enrollment.prepare_review_package(repo, package)
        monkeypatch.setattr(qtc, "_native_prerequisites", _fixture_native_prerequisites)
        with pytest.raises(enrollment.EnrollmentError,
                           match="QTC_NATIVE_PREREQUISITE_UNAVAILABLE:nft"):
            enrollment.authorize_review(
                package, result["package_identity"], tmp_path / "missing.pub",
                tmp_path / "missing.key", tmp_path / "approval.json")
    finally:
        if package.exists():
            import shutil
            shutil.rmtree(package)
