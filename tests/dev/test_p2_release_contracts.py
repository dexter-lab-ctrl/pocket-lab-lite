"""Small fixture-only release admission regressions (no release builds)."""
import hashlib
import io
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import release_source_package as pkg
import release_source_sbom as sbom


def source_fixture(tmp_path):
    archive = tmp_path / "source.tar.gz"
    files = {name: b"fixture" for name in pkg.REQUIRED_SOURCE_MEMBERS}
    files["package.json"] = b'{"dependencies":{"fixture-js":"1.0.0"}}'
    files["package-lock.json"] = b'{"lockfileVersion":3}'
    files["pocket-lab-final-structure/runtime/requirements.txt"] = b"fixture-python==2.0.0\n"
    with tarfile.open(archive, "w:gz") as bundle:
        for name, data in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size = len(data)
            bundle.addfile(member, io.BytesIO(data))
    provenance = tmp_path / "source-provenance.json"
    provenance.write_text(json.dumps({
        "schema_version": pkg.ARCHIVE_SCHEMA, "provenance_schema": pkg.SOURCE_PROVENANCE_SCHEMA,
        "repository": pkg.REPOSITORY, "artifact": archive.name,
        "archive_sha256": pkg._sha256(archive), "source_commit": "a"*40,
        "source_tree": "b"*40, "worktree_state": "clean",
        "selection": {"prefixes": ["."]},
    }))
    return archive, provenance


def spdx():
    return {"spdxVersion":"SPDX-2.3", "SPDXID":"SPDXRef-DOCUMENT", "name":"fixture",
            "documentNamespace":"https://example.invalid/fixture", "dataLicense":"CC0-1.0",
            "creationInfo":{"created":"2026-12-05T10:00:00Z","creators":["Tool: syft-1.50.0"]},
            "packages":[{"name":"fixture-js","SPDXID":"SPDXRef-npm","versionInfo":"1.0.0"},
                        {"name":"fixture-python","SPDXID":"SPDXRef-py","versionInfo":"2.0.0"}],
            "relationships":[{"spdxElementId":"SPDXRef-DOCUMENT","relationshipType":"DESCRIBES",
                              "relatedSpdxElement":"SPDXRef-npm"},
                             {"spdxElementId":"SPDXRef-DOCUMENT","relationshipType":"DESCRIBES",
                              "relatedSpdxElement":"SPDXRef-py"}]}


def stub(monkeypatch, archive, raw, returncode=0):
    monkeypatch.setattr(sbom.shutil, "which", lambda _: "/synthetic/syft")
    def run(args, **kwargs):
        assert args == ["/synthetic/syft", "file:" + str(archive), "-o", "spdx-json"]
        kwargs["stdout"].write(raw)
        return SimpleNamespace(returncode=returncode)
    monkeypatch.setattr(sbom.subprocess, "run", run)


def test_valid_sbom_and_checksum_association(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    stub(monkeypatch, archive, json.dumps(spdx()).encode())
    assert sbom.generate(archive, provenance, expected=[("fixture-js","1.0.0"),("fixture-python","2.0.0")]) == "validated"
    assert sbom.verify_association(archive, provenance) == "validated"
    output = tmp_path / "sbom.spdx.json"
    record = json.loads((tmp_path / "sbom-association.json").read_text())
    assert record["source_sha256"] == pkg._sha256(archive)
    assert record["sbom_sha256"] == pkg._sha256(output)
    assert record["production_coverage"] == "UNQUALIFIED_P7"
    assert record["signed_attestation"] is False
    with output.open("ab") as handle:
        handle.write(b" ")
    with pytest.raises(pkg.SourcePackageError):
        sbom.verify_association(archive, provenance)


@pytest.mark.parametrize("raw,returncode", [(b"",0),(b"bad",0),(b"{}",0),(b"{}",1)])
def test_optional_invalid_sbom_is_recorded_not_published(tmp_path, monkeypatch, raw, returncode):
    archive, provenance = source_fixture(tmp_path)
    stub(monkeypatch, archive, raw, returncode)
    assert sbom.generate(archive, provenance) == "failed"
    assert not (tmp_path / "sbom.spdx.json").exists()
    assert json.loads((tmp_path / "sbom-association.json").read_text())["status"] == "failed"
    assert sbom.verify_association(archive, provenance) == "failed"
    assert not list(tmp_path.glob("*.partial"))


def test_required_invalid_sbom_fails_closed(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    stub(monkeypatch, archive, b"not-json")
    with pytest.raises(pkg.SourcePackageError, match="required SBOM catalog failed"):
        sbom.generate(archive, provenance, required=True)
    assert not (tmp_path / "sbom.spdx.json").exists()
    assert sbom.verify_association(archive, provenance) == "failed"


def test_optional_failure_continues_bounded_dry_run_without_sbom_bytes(tmp_path):
    archive, provenance = source_fixture(tmp_path)
    stub_bin = tmp_path / "bin"
    stub_bin.mkdir()
    syft = stub_bin / "syft"
    syft.write_text("#!/bin/sh\nprintf '%s' 'invalid SPDX output'\n")
    syft.chmod(0o755)
    environment = {**os.environ, "PATH": str(stub_bin) + os.pathsep + os.environ.get("PATH", "")}
    helper = ROOT / "scripts/dev/lite/release_source_sbom.py"
    command = [sys.executable, str(helper), "--archive", str(archive), "--provenance", str(provenance)]
    script = "set -euo pipefail\n" + "\n".join([
        shlex.join(command),
        shlex.join([*command, "--verify"]),
        "test ! -e " + shlex.quote(str(tmp_path / "sbom.spdx.json")),
        "sha256sum sbom-association.json > checksums.txt",
    ])
    result = subprocess.run(["bash", "-c", script], cwd=tmp_path, env=environment,
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    assert "Source SBOM: failed" in result.stdout
    assert "sbom.spdx.json" not in (tmp_path / "checksums.txt").read_text()
    assert "sbom-association.json" in (tmp_path / "checksums.txt").read_text()


def test_concurrent_invocations_preserve_one_successful_pair(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    stub(monkeypatch, archive, json.dumps(spdx()).encode())

    def invoke():
        try:
            return sbom.generate(archive, provenance)
        except pkg.SourcePackageError as exc:
            return type(exc).__name__

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: invoke(), range(2)))
    assert sorted(results) == ["SourcePackageError", "validated"]
    assert sbom.verify_association(archive, provenance) == "validated"
    assert (tmp_path / "sbom.spdx.json").is_file()


def test_real_syft_exact_git_archive_matches_approved_directory(tmp_path):
    """Use the approved existing binary against a tiny exact-commit fixture."""
    executable = os.environ.get("POCKETLAB_P2_REAL_SYFT")
    if not executable:
        pytest.skip("explicit approved Syft binary required; stub lane is separate")
    executable = str(Path(executable).resolve(strict=True))
    version = subprocess.run([executable, "version", "-o", "json"], capture_output=True,
                             text=True, timeout=15, check=True)
    assert json.loads(version.stdout)["version"] == "1.50.0"
    repo = tmp_path / "syft-source-repo"
    repo.mkdir()
    git_run(repo, "init", "--initial-branch=main", "-q")
    git_run(repo, "config", "user.email", "fixture@example.invalid")
    git_run(repo, "config", "user.name", "fixture")
    files = {name: b"fixture" for name in pkg.REQUIRED_SOURCE_MEMBERS}
    files["package.json"] = json.dumps({"name": "synthetic-pocketlab-source", "version": "1.0.0",
                                          "dependencies": {"lodash": "4.17.21"}}).encode()
    files["package-lock.json"] = json.dumps({"name": "synthetic-pocketlab-source", "version": "1.0.0",
                                               "lockfileVersion": 3, "packages": {
                                                   "": {"name": "synthetic-pocketlab-source", "version": "1.0.0",
                                                        "dependencies": {"lodash": "4.17.21"}},
                                                   "node_modules/lodash": {"version": "4.17.21"}}}).encode()
    files["pocket-lab-final-structure/runtime/requirements.txt"] = b"requests==2.32.3\npyyaml==6.0.2\n"
    for name, data in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (repo / ".pocketlab-dev/should-not-ship").parent.mkdir(parents=True)
    (repo / ".pocketlab-dev/should-not-ship").write_text("private")
    git_run(repo, "add", ".")
    git_run(repo, "commit", "-m", "fixture", "-q")
    commit = git_run(repo, "rev-parse", "HEAD").stdout.strip()
    (repo / "package.json").write_text("dirty tracked package")
    (repo / "scripts/dev/lite/private/untracked-secret").parent.mkdir(parents=True, exist_ok=True)
    (repo / "scripts/dev/lite/private/untracked-secret").write_text("private")
    archive = tmp_path / "exact-source.tar.gz"
    git_run(repo, "archive", "--format=tar.gz", "--output=" + str(archive), commit, "--",
            "package.json", "package-lock.json", "scripts/dev/release-dry-run.sh",
            "scripts/dev/lite", "pocket-lab-final-structure/runtime")
    pkg.validate_tar_archive(archive, required_paths=pkg.REQUIRED_SOURCE_MEMBERS)
    approved = tmp_path / "approved-directory"
    approved.mkdir()
    with tarfile.open(archive, "r:gz") as bundle:
        bundle.extractall(approved)
    assert not (approved / ".pocketlab-dev").exists()
    assert not (approved / "scripts/dev/lite/private/untracked-secret").exists()
    groups = sbom.source_coverage(archive)
    catalogs = {}
    for label, source in (("directory", "dir:" + str(approved)), ("archive", "file:" + str(archive))):
        result = subprocess.run([executable, source, "-o", "spdx-json"], capture_output=True,
                                text=True, timeout=120, check=True,
                                env={**os.environ, "SYFT_CHECK_FOR_APP_UPDATE": "false"})
        document = json.loads(result.stdout)
        syft_version, coverage = sbom.validate_spdx(document, groups)
        assert syft_version == "1.50.0"
        assert coverage["npm"]["observed_count"] == coverage["npm"]["declared_count"]
        assert coverage["python"]["observed_count"] == coverage["python"]["declared_count"]
        catalogs[label] = {"spdx": document["spdxVersion"], "packages": len(document["packages"]),
                           "coverage": coverage}
    assert catalogs["directory"]["coverage"] == catalogs["archive"]["coverage"]
    print(json.dumps({"commit": commit, "archive_sha256": pkg._sha256(archive), "catalogs": catalogs}, sort_keys=True))


def test_missing_optional_syft_explicit_skip(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    monkeypatch.setattr(sbom.shutil, "which", lambda _: None)
    assert sbom.generate(archive, provenance) == "skipped"
    assert sbom.verify_association(archive, provenance) == "skipped"
    assert not (tmp_path / "sbom.spdx.json").exists()


def test_missing_dependency_coverage(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    doc = spdx()
    doc["packages"][1]["name"] = "unrelated"
    stub(monkeypatch, archive, json.dumps(doc).encode())
    assert sbom.generate(archive, provenance) == "failed"
    assert not (tmp_path / "sbom.spdx.json").exists()
    assert json.loads((tmp_path / "sbom-association.json").read_text())["reason"] == "DEPENDENCY_COVERAGE_MISSING"


def test_wrong_source_digest_and_destination_conflict(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    data = json.loads(provenance.read_text())
    data["archive_sha256"] = "0"*64
    provenance.write_text(json.dumps(data))
    stub(monkeypatch, archive, json.dumps(spdx()).encode())
    with pytest.raises(pkg.SourcePackageError):
        sbom.generate(archive, provenance)
    data["archive_sha256"] = pkg._sha256(archive)
    provenance.write_text(json.dumps(data))
    (tmp_path / "sbom.spdx.json").write_text("preserved")
    with pytest.raises(pkg.SourcePackageError):
        sbom.generate(archive, provenance)
    assert (tmp_path / "sbom.spdx.json").read_text() == "preserved"


def zip_fixture(path, profile, *, omit=None, extra=None, invalid_manifest=False):
    contract = pkg._coordinated_contract()
    with zipfile.ZipFile(path, "w") as archive:
        for name in sorted(contract["required_members"](profile)):
            if name == omit:
                continue
            if name == contract["DEPENDENCY_MANIFEST"]:
                payload = {"schema_version":1,"profile":"runtime-install-v1","frontend_artifact":"signed-dist.zip",
                           "python_requirements":contract["RUNTIME"]+"requirements.txt","node_lockfile":"package-lock.json",
                           "migration_root":contract["MIGRATION_PREFIX"],"policy_root":contract["POLICY_PREFIX"]}
                archive.writestr(name, "{}" if invalid_manifest else json.dumps(payload))
            else:
                archive.writestr(name, "fixture")
        if extra is not None:
            archive.writestr(extra, "fixture")
    return contract


def git_run(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True)


def exact_commit_zip_fixture(tmp_path):
    contract = pkg._coordinated_contract()
    repo = tmp_path / "synthetic-repo"
    repo.mkdir()
    git_run(repo, "init", "--initial-branch=main", "-q")
    git_run(repo, "config", "user.email", "fixture@example.invalid")
    git_run(repo, "config", "user.name", "fixture")
    for name in sorted(contract["required_members"]("runtime-review-v1")):
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name == "package.json":
            path.write_text(json.dumps({"name": "fixture", "dependencies": {"lodash": "4.17.21"}}))
        elif name == "package-lock.json":
            path.write_text(json.dumps({"lockfileVersion": 3, "packages": {}}))
        elif name.endswith("requirements.txt"):
            path.write_text("requests==2.32.3\npyyaml==6.0.2\n")
        else:
            path.write_text("fixture")
    migration = repo / (contract["MIGRATION_PREFIX"] + "0001_initial.sql")
    migration.parent.mkdir(parents=True, exist_ok=True)
    migration.write_text("SELECT 1;")
    for root in contract["RUNTIME_PROFILE_ROOTS"]:
        if "/" not in root and root.endswith(".json"):
            continue
        path = repo / root
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            (path / "README.md").write_text("fixture root")
    # Tracked private and outside-profile paths prove that the exact profile
    # selection, not merely the validator, defines the package boundary.
    (repo / ".pocketlab-dev/local-state.json").parent.mkdir(parents=True)
    (repo / ".pocketlab-dev/local-state.json").write_text("private")
    (repo / "outside/tracked.txt").parent.mkdir(parents=True)
    (repo / "outside/tracked.txt").write_text("outside")
    git_run(repo, "add", ".")
    git_run(repo, "commit", "-m", "fixture", "-q")
    commit = git_run(repo, "rev-parse", "HEAD").stdout.strip()
    dirty = repo / "pocket-lab-final-structure/runtime/api_fastapi/services/release_runtime.py"
    dirty.write_text("dirty tracked content")
    untracked = repo / "scripts/dev/lite/private/untracked-secret.txt"
    untracked.parent.mkdir(parents=True, exist_ok=True)
    untracked.write_text("untracked private content")
    archive = tmp_path / "pocketlab-lite-source.zip"
    git_run(repo, "archive", "--format=zip", "--output=" + str(archive), commit, "--",
            *contract["RUNTIME_PROFILE_ROOTS"])
    return repo, archive, commit, contract


def test_exact_commit_git_archive_uses_registered_profile_and_identity(tmp_path):
    repo, archive, commit, contract = exact_commit_zip_fixture(tmp_path)
    result = pkg.validate_zip_archive(archive, coordinated_profile="runtime-review-v1")
    assert set(result["required_members"]) == set(contract["required_members"]("runtime-review-v1"))
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        assert bundle.read("pocket-lab-final-structure/runtime/api_fastapi/services/release_runtime.py") == b"fixture"
    assert not any(name.startswith(".pocketlab-dev/") for name in names)
    assert "outside/tracked.txt" not in names
    assert "scripts/dev/lite/private/untracked-secret.txt" not in names
    manifest = tmp_path / "pocketlab-lite-release.json"
    tag = "lite-2026.12.05.1"
    manifest.write_text(json.dumps({
        "source_commit": commit,
        "release_tag": tag,
        "coordinated_source": {
            "schema_version": 2,
            "artifact": archive.name,
            "sha256": pkg._sha256(archive),
            "source_commit": commit,
            "profile": "runtime-review-v1",
        },
    }))
    pkg.validate_coordinated_declaration(archive, manifest, "runtime-review-v1", commit, tag)
    runtime_root = ROOT / "pocket-lab-final-structure/runtime"
    sys.path.insert(0, str(runtime_root))
    from api_fastapi.services import lite_release_package as consumer
    from api_fastapi.services.lite_lifecycle_contract import canonical_bytes
    with zipfile.ZipFile(archive) as bundle:
        files = {name: bundle.read(name) for name in bundle.namelist() if not name.endswith("/")}
    policy_inventory = canonical_bytes([{"path": name, "sha256": hashlib.sha256(data).hexdigest()}
                                       for name, data in sorted(files.items())
                                       if name.startswith(consumer.POLICY_PREFIX) and name.endswith(".rego")])
    migration_inventory = canonical_bytes([{"path": name, "sha256": hashlib.sha256(data).hexdigest()}
                                          for name, data in sorted(files.items())
                                          if name.startswith(consumer.MIGRATION_PREFIX) and name.endswith(".sql")])
    inspected = consumer.inspect_source(io.BytesIO(archive.read_bytes()),
        declaration={"source_commit": commit, "sha256": pkg._sha256(archive), "profile": consumer.RUNTIME_PROFILE},
        policy_inventory=policy_inventory, migration_inventory=migration_inventory)
    assert inspected["state"] == "inventory_verified"
    assert inspected["execution_eligible"] is False
    assert git_run(repo, "status", "--short").stdout.splitlines()


@pytest.mark.parametrize("case", [
    "nested-private", "outside", "missing-dependency", "parent-traversal", "absolute",
    "duplicate-normalized", "file-directory", "symlink", "special", "corrupt",
    "private-config", "noncanonical", "case-collision",
])
def test_coordinated_zip_negative_matrix_rejects_intended_case(tmp_path, case):
    profile = "runtime-install-v1" if case == "missing-dependency" else "runtime-review-v1"
    archive = tmp_path / "negative.zip"
    omit = pkg._coordinated_contract()["DEPENDENCY_MANIFEST"] if case == "missing-dependency" else None
    extra = {
        "nested-private": ".pocketlab-dev/nested/state",
        "outside": "docs/outside.md",
        "parent-traversal": "../escape",
        "absolute": "/escape",
        "private-config": "scripts/dev/lite/.env",
        "noncanonical": "scripts/dev/lite//noncanonical",
        "case-collision": "package.JSON",
    }.get(case)
    zip_fixture(archive, profile, omit=omit, extra=extra)
    if case == "duplicate-normalized":
        with pytest.warns(UserWarning, match="Duplicate name"):
            with zipfile.ZipFile(archive, "a") as bundle:
                bundle.writestr("package.json", "duplicate")
    elif case == "file-directory":
        with zipfile.ZipFile(archive, "a") as bundle:
            bundle.writestr("scripts/dev/lite/backend_runtime_promotion.py/child", "file")
    elif case in {"symlink", "special"}:
        info = zipfile.ZipInfo("scripts/dev/lite/special")
        info.create_system = 3
        mode = stat.S_IFLNK if case == "symlink" else stat.S_IFCHR
        info.external_attr = (mode | 0o600) << 16
        with zipfile.ZipFile(archive, "a") as bundle:
            bundle.writestr(info, "target")
    elif case == "corrupt":
        with zipfile.ZipFile(archive) as bundle:
            info = bundle.infolist()[0]
        raw = bytearray(archive.read_bytes())
        offset = info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)
        raw[offset] ^= 0x01
        archive.write_bytes(raw)
    expected = {
        "nested-private": "forbidden",
        "outside": "outside the approved profile",
        "missing-dependency": "missing required file members",
        "parent-traversal": "path",
        "absolute": "path",
        "duplicate-normalized": "duplicate normalized",
        "file-directory": "conflicting file or directory",
        "symlink": "invalid or special member",
        "special": "invalid or special member",
        "corrupt": "CRC",
        "private-config": "forbidden",
        "noncanonical": "path",
        "case-collision": "duplicate normalized",
    }[case]
    with pytest.raises(pkg.SourcePackageError, match=expected):
        pkg.validate_zip_archive(archive, coordinated_profile=profile)


def test_required_member_override_cannot_weaken_registered_profile(tmp_path):
    archive = tmp_path / "weakened.zip"
    required = pkg._coordinated_contract()["RUNTIME_PROFILE_REQUIRED"]
    zip_fixture(archive, "runtime-review-v1", omit=next(iter(sorted(required))))
    with pytest.raises(pkg.SourcePackageError, match="missing required file members"):
        pkg.validate_zip_archive(archive, required_paths=("package.json",),
                                 coordinated_profile="runtime-review-v1")


def test_zip_admission_limits_are_tested_with_small_boundary_mocks(tmp_path, monkeypatch):
    archive = tmp_path / "bounded.zip"
    zip_fixture(archive, "runtime-review-v1")
    contract = pkg._coordinated_contract()

    def limited(**overrides):
        monkeypatch.setattr(pkg, "_coordinated_contract", lambda: {**contract, **overrides})
        with pytest.raises(pkg.SourcePackageError):
            pkg.validate_zip_archive(archive, coordinated_profile="runtime-review-v1")

    limited(MAX_SOURCE_BYTES=archive.stat().st_size - 1)
    limited(MAX_EXPANDED_BYTES=1)
    limited(MAX_MEMBER_BYTES=1)
    limited(MAX_ENTRIES=1)


@pytest.mark.parametrize("profile", ["runtime-review-v1","runtime-install-v1"])
def test_zip_every_required_member(tmp_path, profile):
    archive = tmp_path / "source.zip"
    contract = zip_fixture(archive, profile)
    assert pkg.validate_zip_archive(archive, coordinated_profile=profile)["profile"] == profile
    for name in sorted(contract["required_members"](profile)):
        zip_fixture(archive, profile, omit=name)
        with pytest.raises(pkg.SourcePackageError):
            pkg.validate_zip_archive(archive, coordinated_profile=profile)


@pytest.mark.parametrize("extra", ["../escape","/escape",".pocketlab-dev/private","scripts/dev/lite/.env","package.JSON"])
def test_zip_rejects_escape_private_and_collision(tmp_path, extra):
    archive = tmp_path / "source.zip"
    zip_fixture(archive, "runtime-review-v1", extra=extra)
    with pytest.raises(pkg.SourcePackageError):
        pkg.validate_zip_archive(archive, coordinated_profile="runtime-review-v1")


def test_zip_rejects_special_and_dependency_manifest(tmp_path):
    archive = tmp_path / "source.zip"
    zip_fixture(archive, "runtime-install-v1", invalid_manifest=True)
    with pytest.raises(pkg.SourcePackageError):
        pkg.validate_zip_archive(archive, coordinated_profile="runtime-install-v1")
    zip_fixture(archive, "runtime-review-v1")
    info = zipfile.ZipInfo("scripts/dev/lite/link")
    info.create_system = 3
    info.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive, "a") as bundle:
        bundle.writestr(info, "elsewhere")
    with pytest.raises(pkg.SourcePackageError):
        pkg.validate_zip_archive(archive, coordinated_profile="runtime-review-v1")


def test_zip_declaration_bound_to_exact_bytes(tmp_path):
    archive = tmp_path / "pocketlab-lite-source.zip"
    manifest = tmp_path / "pocketlab-lite-release.json"
    profile = "runtime-review-v1"
    commit, tag = "a"*40, "lite-2026.12.05.1"
    zip_fixture(archive, profile)
    value = {"source_commit":commit,"release_tag":tag,"coordinated_source":{
        "schema_version":2,"artifact":archive.name,"sha256":pkg._sha256(archive),
        "source_commit":commit,"profile":profile}}
    manifest.write_text(json.dumps(value))
    pkg.validate_coordinated_declaration(archive, manifest, profile, commit, tag)
    for field, bad in [("sha256","0"*64),("source_commit","b"*40),("profile","runtime-install-v1"),("artifact","other.zip")]:
        changed = json.loads(json.dumps(value))
        changed["coordinated_source"][field] = bad
        manifest.write_text(json.dumps(changed))
        with pytest.raises(pkg.SourcePackageError):
            pkg.validate_coordinated_declaration(archive, manifest, profile, commit, tag)

def test_source_changes_during_catalog(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    monkeypatch.setattr(sbom.shutil, "which", lambda _: "/synthetic/syft")
    def run(args, **kwargs):
        kwargs["stdout"].write(json.dumps(spdx()).encode())
        with archive.open("ab") as handle:
            handle.write(b"changed")
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(sbom.subprocess,"run",run)
    with pytest.raises(pkg.SourcePackageError):
        sbom.generate(archive,provenance)
    assert not (tmp_path/"sbom.spdx.json").exists()


def test_interrupted_pair_publication_does_not_leave_final_sbom(tmp_path, monkeypatch):
    archive, provenance = source_fixture(tmp_path)
    stub(monkeypatch,archive,json.dumps(spdx()).encode())
    original = sbom.atomic_record
    def fail_success(path,payload):
        if payload["status"].startswith("validated"):
            raise OSError("synthetic publication failure")
        return original(path,payload)
    monkeypatch.setattr(sbom,"atomic_record",fail_success)
    with pytest.raises(pkg.SourcePackageError):
        sbom.generate(archive,provenance)
    assert not (tmp_path/"sbom.spdx.json").exists()
    assert json.loads((tmp_path/"sbom-association.json").read_text())["status"] == "failed"


def test_real_syft_explicit_pinned_fixture(tmp_path, monkeypatch):
    """Opt-in only. Operator supplies existing independently verified tool binary."""
    import os
    import subprocess
    executable = os.environ.get("POCKETLAB_P2_REAL_SYFT")
    if not executable:
        pytest.skip("explicit approved Syft binary required; stub lane is separate")
    executable = str(Path(executable).resolve(strict=True))
    version = subprocess.run([executable,"version","-o","json"],capture_output=True,
                             text=True,timeout=15,check=True)
    assert json.loads(version.stdout)["version"] == "1.50.0"
    archive, provenance = source_fixture(tmp_path)
    package = {"name":"synthetic-pocketlab-source","version":"1.0.0",
               "dependencies":{"lodash":"4.17.21"}}
    lock = {"name":package["name"],"version":"1.0.0","lockfileVersion":3,
            "requires":True,"packages":{"":{"name":package["name"],"version":"1.0.0",
            "dependencies":package["dependencies"]},"node_modules/lodash":{"version":"4.17.21"}}}
    files = {name:b"fixture" for name in pkg.REQUIRED_SOURCE_MEMBERS}
    files["package.json"] = json.dumps(package).encode()
    files["package-lock.json"] = json.dumps(lock).encode()
    requirements = b"requests==2.32.3\npyyaml==6.0.2\n"
    files["requirements.txt"] = requirements
    files["pocket-lab-final-structure/runtime/requirements.txt"] = requirements
    with tarfile.open(archive,"w:gz") as bundle:
        for name,data in sorted(files.items()):
            member = tarfile.TarInfo(name)
            member.size = len(data)
            bundle.addfile(member,io.BytesIO(data))
    value = json.loads(provenance.read_text())
    value["archive_sha256"] = pkg._sha256(archive)
    provenance.write_text(json.dumps(value))
    monkeypatch.setattr(sbom.shutil,"which",lambda _:executable)
    monkeypatch.setenv("SYFT_CHECK_FOR_APP_UPDATE","false")
    assert sbom.generate(archive,provenance,required=True,expected=[
        ("synthetic-pocketlab-source","1.0.0"),("lodash","4.17.21"),
        ("requests","2.32.3"),("pyyaml","6.0.2")]) == "validated"
    assert sbom.verify_association(archive,provenance) == "validated"
