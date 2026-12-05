"""Small fixture-only release admission regressions (no release builds)."""
import hashlib
import io
import json
from pathlib import Path
import stat
import sys
import tarfile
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
def test_invalid_sbom_not_published(tmp_path, monkeypatch, raw, returncode):
    archive, provenance = source_fixture(tmp_path)
    stub(monkeypatch, archive, raw, returncode)
    with pytest.raises(pkg.SourcePackageError):
        sbom.generate(archive, provenance)
    assert not (tmp_path / "sbom.spdx.json").exists()
    assert json.loads((tmp_path / "sbom-association.json").read_text())["status"] == "failed"
    assert not list(tmp_path.glob("*.partial"))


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
    with pytest.raises(pkg.SourcePackageError):
        sbom.generate(archive, provenance)
    assert not (tmp_path / "sbom.spdx.json").exists()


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
