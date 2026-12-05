from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import zipfile

import pytest


ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts/dev/lite/release_source_package.py"
spec = importlib.util.spec_from_file_location("release_source_package_test", MODULE_PATH)
release_source_package = importlib.util.module_from_spec(spec)
assert spec and spec.loader
sys.modules[spec.name] = release_source_package
spec.loader.exec_module(release_source_package)


def git(repo: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=check,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def fixture_repo(tmp_path: Path) -> tuple[Path, tuple[str, ...]]:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.email", "storage@example.invalid")
    git(repo, "config", "user.name", "Storage Fixture")

    required = ("src/app.py", "canonical/fixture.json")
    (repo / required[0]).parent.mkdir(parents=True)
    (repo / required[0]).write_text("tracked source\n", encoding="utf-8")
    (repo / required[1]).parent.mkdir(parents=True)
    (repo / required[1]).write_text('{"fixture":true}\n', encoding="utf-8")
    (repo / "docs/evidence.md").parent.mkdir(parents=True)
    (repo / "docs/evidence.md").write_text("canonical evidence\n", encoding="utf-8")

    for path in (
        ".pocketlab-dev/root-state.json",
        "nested/.pocketlab-dev/nested-state.json",
        "historical/.pocketlab-dev/releases/old.tar.gz",
        ".env",
    ):
        target = repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("private or generated\n", encoding="utf-8")

    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "fixture")
    return repo, required


def archive_names(path: Path) -> dict[str, str]:
    with tarfile.open(path, "r:gz") as archive:
        return {
            member.name.rstrip("/"): "directory" if member.isdir() else "file"
            for member in archive.getmembers()
        }


def test_tracked_source_selection_excludes_local_state_and_untracked_credentials(tmp_path: Path):
    repo, required = fixture_repo(tmp_path)
    (repo / "untracked-credential.env").write_text("token=never-package\n", encoding="utf-8")
    (repo / "untracked-history.tar.gz").write_bytes(b"not source")
    output = tmp_path / "release" / "source.tar.gz"

    result = release_source_package.create_archive(
        repo,
        output,
        required_paths=required,
        provenance_path=output.with_name("source-provenance.json"),
    )

    names = archive_names(output)
    assert set(required) <= names.keys()
    assert "docs/evidence.md" in names
    assert not any(".pocketlab-dev" in name for name in names)
    assert "untracked-credential.env" not in names
    assert "untracked-history.tar.gz" not in names
    assert result["worktree_state"] == "untracked-only"
    assert json.loads(output.with_name("source-provenance.json").read_text())[
        "selection"
    ]["excluded_tracked_count"] >= 4


def test_clean_worktree_provenance_is_explicit(tmp_path: Path):
    repo, required = fixture_repo(tmp_path)
    output = tmp_path / "source.tar.gz"
    result = release_source_package.create_archive(
        repo,
        output,
        required_paths=required,
    )
    assert result["worktree_state"] == "clean"
    assert output.is_file()


@pytest.mark.parametrize(
    "version",
    ["", ".", "..", "../escape", "release/child", r"release\child"],
)
def test_release_output_rejects_navigation_and_noncanonical_versions(tmp_path: Path, version: str):
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_release_output_directory(repo, version)


def test_release_output_accepts_existing_version_style_and_rejects_symlink_roots(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    destination = release_source_package.validate_release_output_directory(
        repo, "lite-2026.11.26.2"
    )
    assert destination == (repo / ".pocketlab-dev/releases/lite-2026.11.26.2").resolve()
    assert destination.is_dir()

    symlink_root = tmp_path / "symlink-root"
    symlink_root.mkdir()
    external = tmp_path / "external-root"
    external.mkdir()
    (symlink_root / ".pocketlab-dev").symlink_to(external, target_is_directory=True)
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_release_output_directory(symlink_root, "safe")

    symlink_destination = tmp_path / "symlink-destination"
    symlink_destination.mkdir()
    releases = symlink_destination / ".pocketlab-dev/releases"
    releases.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (releases / "safe").symlink_to(outside, target_is_directory=True)
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_release_output_directory(symlink_destination, "safe")


def test_dirty_tracked_worktree_content_is_packaged_with_head_identity(tmp_path: Path):
    repo, required = fixture_repo(tmp_path)
    head = git(repo, "rev-parse", "HEAD")
    (repo / "src/app.py").write_text("modified tracked source\n", encoding="utf-8")
    output = tmp_path / "source.tar.gz"
    provenance = tmp_path / "source-provenance.json"

    release_source_package.create_archive(
        repo,
        output,
        required_paths=required,
        provenance_path=provenance,
    )

    with tarfile.open(output, "r:gz") as archive:
        member = archive.getmember("src/app.py")
        assert archive.extractfile(member).read() == b"modified tracked source\n"
    payload = json.loads(provenance.read_text(encoding="utf-8"))
    assert payload["source_commit"] == head
    assert payload["worktree_state"] == "dirty-tracked"


def test_source_identity_mismatch_is_rejected(tmp_path: Path):
    repo, required = fixture_repo(tmp_path)
    output = tmp_path / "source.tar.gz"
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.create_archive(
            repo,
            output,
            required_paths=required,
            source_identity=("0" * 40, "1" * 40),
        )
    assert not output.exists()


def test_runtime_and_bootstrap_profiles_keep_separate_archive_boundaries(tmp_path: Path):
    repo, _required = fixture_repo(tmp_path)
    runtime = repo / "pocket-lab-final-structure/runtime"
    bootstrap = repo / "pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/scripts"
    (runtime / "requirements.txt").parent.mkdir(parents=True, exist_ok=True)
    (runtime / "requirements.txt").write_text("fixture\n", encoding="utf-8")
    (runtime / "api_fastapi/main.py").parent.mkdir(parents=True, exist_ok=True)
    (runtime / "api_fastapi/main.py").write_text("main\n", encoding="utf-8")
    (bootstrap / "bootstrap.sh").parent.mkdir(parents=True, exist_ok=True)
    (bootstrap / "bootstrap.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "profiles")

    runtime_archive = tmp_path / "runtime.tar.gz"
    bootstrap_archive = tmp_path / "bootstrap.tar.gz"
    release_source_package.create_archive(
        repo,
        runtime_archive,
        prefixes=("pocket-lab-final-structure/runtime",),
        required_paths=release_source_package.REQUIRED_RUNTIME_MEMBERS,
    )
    release_source_package.create_archive(
        repo,
        bootstrap_archive,
        prefixes=("pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched",),
        required_paths=release_source_package.REQUIRED_BOOTSTRAP_MEMBERS,
    )

    runtime_names = archive_names(runtime_archive)
    bootstrap_names = archive_names(bootstrap_archive)
    assert all(name.startswith("pocket-lab-final-structure/runtime/") for name in runtime_names)
    assert all(
        name.startswith("pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/")
        for name in bootstrap_names
    )


def write_tar(path: Path, members: list[tarfile.TarInfo]) -> None:
    with tarfile.open(path, "w:gz") as archive:
        for member in members:
            data = b"fixture"
            if member.isfile():
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
            else:
                archive.addfile(member)


@pytest.mark.parametrize(
    "member_name",
    ["../escape.txt", "/absolute.txt", "folder/../escape.txt", "a\\b.txt"],
)
def test_archive_traversal_paths_are_rejected(tmp_path: Path, member_name: str):
    archive = tmp_path / "unsafe.tar.gz"
    member = tarfile.TarInfo(member_name)
    write_tar(archive, [member])
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_tar_archive(archive)


def test_archive_links_special_files_and_duplicate_paths_are_rejected(tmp_path: Path):
    symlink = tarfile.TarInfo("safe-link")
    symlink.type = tarfile.SYMTYPE
    symlink.linkname = "../outside"
    hardlink = tarfile.TarInfo("hard-link")
    hardlink.type = tarfile.LNKTYPE
    hardlink.linkname = "target"
    with pytest.raises(release_source_package.SourcePackageError):
        archive = tmp_path / "symlink.tar.gz"
        write_tar(archive, [symlink])
        release_source_package.validate_tar_archive(archive)
    with pytest.raises(release_source_package.SourcePackageError):
        archive = tmp_path / "hardlink.tar.gz"
        write_tar(archive, [hardlink])
        release_source_package.validate_tar_archive(archive)

    duplicate = tmp_path / "duplicate.tar.gz"
    first = tarfile.TarInfo("same.txt")
    second = tarfile.TarInfo("same.txt")
    write_tar(duplicate, [first, second])
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_tar_archive(duplicate)

    conflict = tmp_path / "conflict.tar.gz"
    parent_file = tarfile.TarInfo("same")
    child_file = tarfile.TarInfo("same/child.txt")
    write_tar(conflict, [parent_file, child_file])
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_tar_archive(conflict)


def test_forbidden_members_and_missing_required_members_fail_closed(tmp_path: Path):
    forbidden = tmp_path / "forbidden.tar.gz"
    member = tarfile.TarInfo("nested/.pocketlab-dev/state.json")
    write_tar(forbidden, [member])
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_tar_archive(forbidden)

    missing = tmp_path / "missing.tar.gz"
    member = tarfile.TarInfo("present.txt")
    write_tar(missing, [member])
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_tar_archive(missing, required_paths=("required.txt",))

    outside_profile = tmp_path / "outside-profile.tar.gz"
    runtime_member = tarfile.TarInfo("pocket-lab-final-structure/runtime/ok.txt")
    outside_member = tarfile.TarInfo("docs/not-runtime.txt")
    write_tar(outside_profile, [runtime_member, outside_member])
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_tar_archive(
            outside_profile,
            allowed_prefixes=("pocket-lab-final-structure/runtime",),
        )


def test_failed_archive_validation_does_not_publish_or_leave_partial_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    repo, required = fixture_repo(tmp_path)
    output = tmp_path / "release" / "source.tar.gz"

    def write_malicious(_selection, temporary, _repo_root):
        member = tarfile.TarInfo("../escape.txt")
        write_tar(temporary, [member])
        return "0" * 64, 1, 1

    monkeypatch.setattr(release_source_package, "_write_tar_archive", write_malicious)
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.create_archive(repo, output, required_paths=required)
    assert not output.exists()
    assert not list(output.parent.glob("*.partial"))


def test_interrupted_archive_creation_does_not_publish_or_leave_partial_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
):
    repo, required = fixture_repo(tmp_path)
    output = tmp_path / "release" / "source.tar.gz"

    def interrupt(_selection, temporary, _repo_root):
        temporary.write_bytes(b"partial archive bytes")
        raise KeyboardInterrupt("fixture interruption")

    monkeypatch.setattr(release_source_package, "_write_tar_archive", interrupt)
    with pytest.raises(KeyboardInterrupt):
        release_source_package.create_archive(repo, output, required_paths=required)
    assert not output.exists()
    assert not list(output.parent.glob("*.partial"))


def test_concurrent_same_destination_publishes_once_without_clobbering(tmp_path: Path):
    repo, required = fixture_repo(tmp_path)
    output = tmp_path / "concurrent" / "source.tar.gz"
    provenance = output.with_name("source-provenance.json")
    command = [
        sys.executable,
        str(MODULE_PATH),
        "create",
        "--profile",
        "source",
        "--repo-root",
        str(repo),
        "--output",
        str(output),
        "--provenance",
        str(provenance),
    ]
    for path in required:
        command.extend(("--required", path))

    first = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    second = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    first_result = first.communicate(timeout=30)
    second_result = second.communicate(timeout=30)

    assert sorted((first.returncode, second.returncode)) == [0, 2]
    assert output.is_file()
    assert provenance.is_file()
    release_source_package.validate_tar_archive(output, required_paths=required)
    assert not list(output.parent.glob("*.partial"))


def test_coordinated_zip_validator_rejects_local_state_and_traversal(tmp_path: Path):
    archive = tmp_path / "coordinated.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("scripts/dev/lite/allowed.py", "ok")
        bundle.writestr(".pocketlab-dev/leak.txt", "bad")
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_zip_archive(
            archive,
            allowed_prefixes=("scripts/dev/lite",),
        )

    traversal = tmp_path / "traversal.zip"
    with zipfile.ZipFile(traversal, "w") as bundle:
        bundle.writestr("../escape.txt", "bad")
    with pytest.raises(release_source_package.SourcePackageError):
        release_source_package.validate_zip_archive(traversal)


def test_release_contract_keeps_pwa_assets_and_separates_source_artifact():
    dry_run = (ROOT / "scripts/dev/release-dry-run.sh").read_text(encoding="utf-8")
    workflow = (ROOT / ".github/workflows/release-dist.yml").read_text(encoding="utf-8")
    for artifact in ("dist.zip", "checksums.txt", "pocketlab-lite-release.json"):
        assert artifact in workflow
    for archive_name in (
        "pocketlab-source-$version.tar.gz",
        "pocketlab-runtime-$version.tar.gz",
        "pocketlab-bootstrap-$version.tar.gz",
    ):
        assert archive_name in dry_run
    assert "release_source_package.py create" in dry_run
    assert 'release_source_sbom.py --archive "$source_archive"' in dry_run
    assert 'release_source_sbom.py --verify --archive "$source_archive"' in dry_run
    helper = (ROOT / "scripts/dev/lite/release_source_sbom.py").read_text(encoding="utf-8")
    assert '"file:" + str(archive)' in helper
    assert "release_source_package.py validate-zip" in workflow
