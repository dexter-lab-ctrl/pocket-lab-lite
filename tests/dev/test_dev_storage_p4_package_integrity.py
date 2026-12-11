"""P4.5 pinned-tree archive checks — authored, not executed."""
import hashlib
import io
import os
from pathlib import Path
import sys
import tarfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
import dev_storage_package_integrity as integrity
import dev_storage_package_authority as package_authority
import dev_storage_policy as p


@pytest.mark.parametrize("payload,expected_error", [(b"reviewed", None), (b"modified", "P4_PACKAGE_GIT_BLOB_CHANGED")])
def test_managed_package_verifies_actual_archive_bytes(tmp_path, monkeypatch, payload, expected_error):
    reviewed = b"reviewed"
    oid = hashlib.sha1(b"blob 8\0" + reviewed).hexdigest()
    monkeypatch.setattr(integrity, "expected_members",
                        lambda *args: ({"source.txt": ("100644", oid)}, set(), 0))
    path = tmp_path / "developer-source.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        item = tarfile.TarInfo("source.txt")
        item.size = len(payload)
        item.mode = 0o644
        archive.addfile(item, io.BytesIO(payload))
    selection = hashlib.sha256(b"source.txt\0" + hashlib.sha256(reviewed).digest() + b"\n")
    provenance = {"source_commit": "a" * 40, "source_tree": "b" * 40,
                  "archive_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                  "selection": {"prefixes": ["."], "selected_file_count": 1,
                                "selected_byte_count": 8, "excluded_tracked_count": 0,
                                "missing_deleted_tracked_count": 0,
                                "selection_sha256": selection.hexdigest()}}
    fd = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        if expected_error:
            with pytest.raises(p.PolicyError, match=expected_error):
                integrity.verify_archive(tmp_path, fd, path.name, provenance)
        else:
            integrity.verify_archive(tmp_path, fd, path.name, provenance)
    finally:
        os.close(fd)


@pytest.mark.parametrize("member_name", ["./source.txt", "other/../source.txt"])
def test_managed_package_rejects_noncanonical_member_names(tmp_path, monkeypatch, member_name):
    reviewed = b"reviewed"
    oid = hashlib.sha1(b"blob 8\0" + reviewed).hexdigest()
    monkeypatch.setattr(integrity, "expected_members",
                        lambda *args: ({"source.txt": ("100644", oid)}, set(), 0))
    path = tmp_path / "developer-source.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        item = tarfile.TarInfo(member_name)
        item.size = len(reviewed)
        archive.addfile(item, io.BytesIO(reviewed))
    provenance = {"source_commit": "a" * 40, "source_tree": "b" * 40,
                  "archive_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    fd = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        with pytest.raises((p.PolicyError, integrity.package.SourcePackageError)):
            integrity.verify_archive(tmp_path, fd, path.name, provenance)
    finally:
        os.close(fd)


def test_managed_package_uses_distinct_registered_copy_only_profile():
    import dev_storage_profiles as profiles
    from dev_storage_authority import registered_authority
    authority = registered_authority(p.ROOT, "source-packaging", artifact_class=profiles.PACKAGE_CLASS)
    assert authority.profile == profiles.PACKAGE
    assert authority.profile != profiles.COMPRESSED
    assert authority.capabilities == {"archive", "restore", "recover"}
    member = [{"name": "developer-source.tar.gz", "type": "file", "size": 100, "sha256": "a" * 64}]
    assert profiles.select("source-packaging", member, profiles.PACKAGE) == profiles.binding(profiles.PACKAGE)
    with pytest.raises(p.PolicyError):
        profiles.select("source-packaging", member, profiles.COMPRESSED)


def test_standard_package_classification_uses_only_exact_active_context(monkeypatch):
    import dev_storage_profiles as profiles

    context = {
        "assurance_profile": "standard",
        "production_activation": False,
        "execution_authorization": False,
        "producer_id": "source-packaging",
        "artifact_class": profiles.PACKAGE_CLASS,
        "producer_run_id": "a" * 32,
        "action": "archive",
        "key_id": hashlib.sha256(bytes.fromhex("c" * 64)).hexdigest(),
        "public_key": "c" * 64,
    }
    owner = {"run_id": "a" * 32}
    body = {"key_id": context["key_id"], "public_key": "c" * 64}
    monkeypatch.setattr(package_authority.qualification, "current_body", lambda: context)

    assert package_authority._classification_key(None, Path("/owned"), owner, body, "now") == {
        "key": "c" * 64,
        "key_id": context["key_id"],
    }

    context["public_key"] = "d" * 64
    context["key_id"] = hashlib.sha256(bytes.fromhex("d" * 64)).hexdigest()
    assert package_authority._classification_key(None, Path("/owned"), owner, body, "now") == {
        "key": "c" * 64,
        "key_id": body["key_id"],
    }

    monkeypatch.setitem(context, "producer_run_id", "d" * 32)
    with pytest.raises(p.PolicyError, match="P4_PACKAGE_CLASSIFICATION_UNTRUSTED"):
        package_authority._classification_key(None, Path("/owned"), owner, body, "now")

@pytest.mark.parametrize("field", ["active_references", "retained_references",
                                  "incoming_references", "unresolved_transactions",
                                  "conflicting_references"])
def test_stage2a_classification_rejects_durable_dependencies(tmp_path, monkeypatch, field):
    import dev_storage_dependency_authority as dependencies
    view = dict(publication_complete=True, unresolved_transactions=[],
                conflicting_references=[], active_references=[],
                retained_references=[], incoming_references=[])
    view[field] = ["unresolved"]
    monkeypatch.setattr(dependencies, "require_publication", lambda *args: {})
    monkeypatch.setattr(dependencies, "target_status", lambda *args: view)
    with pytest.raises(p.PolicyError, match="P4_PACKAGE_REFERENCE_PRESENT"):
        package_authority.require_classification_dependencies(tmp_path, {})


def test_stage2a_release_dry_run_cannot_adopt_managed_package_namespace(tmp_path):
    with pytest.raises(integrity.package.SourcePackageError, match="reserved"):
        integrity.package.validate_release_output_directory(tmp_path, "p4-developer-packages")
    assert not (tmp_path / ".pocketlab-dev").exists()
