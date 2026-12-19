"""Unprivileged QTC Owner-review package and approval-helper fixtures."""
from __future__ import annotations

from pathlib import Path
import hashlib
import os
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
