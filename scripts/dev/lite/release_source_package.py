#!/usr/bin/env python3
"""Build and validate bounded Pocket Lab Lite release source archives.

The release dry-run must package the current tracked working-tree contents,
not an unbounded filesystem walk.  This module deliberately uses Git only to
select paths; file bytes are read from the current worktree so supported dirty
tracked edits remain visible.  Untracked paths are never selected.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import runpy
import stat
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Iterable, Sequence
import zipfile


ARCHIVE_SCHEMA = "pocketlab-lite.source-archive/v1"
SOURCE_PROVENANCE_SCHEMA = "pocketlab-lite.source-provenance/v1"
REPOSITORY = "dexter-lab-ctrl/pocket-lab-lite"
RELEASE_VERSION_RE = re.compile(r"^[A-Za-z0-9._-]+$")

# These are local/generated namespaces, not source extensions.  Tracked
# canonical docs, schemas, fixtures and evidence remain eligible unless they
# are inside one of these explicitly prohibited namespaces.
FORBIDDEN_COMPONENTS = frozenset(
    {
        ".git",
        ".pocketlab-dev",
        ".venv",
        "node_modules",
        "dist",
        "site",
        "storybook-static",
        "allure-results",
        "playwright-report",
        "test-results",
        ".pytest_cache",
        "__pycache__",
        "coverage",
        "htmlcov",
        "playwright-mcp",
        "qualification-runs",
        "coordinated-runtime",
    }
)

# Only well-known credential/configuration names are excluded.  This is
# intentionally not a broad extension filter: tracked fixtures and canonical
# evidence must not disappear because of a generic suffix.
FORBIDDEN_BASENAMES = frozenset(
    {
        ".env",
        ".env.local",
        ".env.development",
        ".env.production",
        ".env.test",
        ".npmrc",
        "credentials",
        "credentials.json",
        "credentials.yaml",
        "credentials.yml",
        "secrets.json",
        "secrets.yaml",
        "secrets.yml",
        "id_rsa",
        "id_ed25519",
    }
)

REQUIRED_SOURCE_MEMBERS = (
    "package.json",
    "package-lock.json",
    "scripts/dev/release-dry-run.sh",
    "scripts/dev/lite/release_artifact_check.py",
)
REQUIRED_RUNTIME_MEMBERS = (
    "pocket-lab-final-structure/runtime/requirements.txt",
    "pocket-lab-final-structure/runtime/api_fastapi/main.py",
)
REQUIRED_BOOTSTRAP_MEMBERS = (
    "pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/scripts/bootstrap.sh",
)


class SourcePackageError(RuntimeError):
    """Raised when selection, archive creation or validation is unsafe."""


def validate_release_output_directory(repo_root: Path, version: str) -> Path:
    """Create and return a canonical, contained release output directory.

    Release names remain intentionally compatible with the existing dry-run
    contract (periods, underscores and hyphens are valid), but path-navigation
    components and symlinked output roots are never accepted.  The returned
    directory is a direct child of the real ``.pocketlab-dev/releases`` root.
    """

    if not isinstance(version, str) or not RELEASE_VERSION_RE.fullmatch(version):
        raise SourcePackageError(f"invalid release dry-run version: {version}")
    if version in {".", ".."}:
        raise SourcePackageError("release dry-run version cannot be a path-navigation component")
    # This namespace belongs exclusively to the managed developer package
    # producer. Ordinary dry-run publication must not adopt its root.
    if version == "p4-developer-packages":
        raise SourcePackageError("release dry-run version is reserved for managed developer packages")

    repo_root = Path(repo_root).absolute()
    if repo_root.is_symlink() or not repo_root.is_dir():
        raise SourcePackageError("release repository root must be a real directory")
    repo_root = repo_root.resolve(strict=True)
    private_root = repo_root / ".pocketlab-dev"
    releases_root = private_root / "releases"

    for candidate in (private_root, releases_root):
        if candidate.is_symlink():
            raise SourcePackageError(f"release output root is a symlink: {candidate}")

    private_root.mkdir(mode=0o700, exist_ok=True)
    releases_root.mkdir(mode=0o700, exist_ok=True)
    if (
        private_root.is_symlink()
        or releases_root.is_symlink()
        or not private_root.is_dir()
        or not releases_root.is_dir()
    ):
        raise SourcePackageError("release output root is not a real directory")

    canonical_root = releases_root.resolve(strict=True)
    expected_root = private_root.resolve(strict=True) / "releases"
    if canonical_root != expected_root or not _under(repo_root, canonical_root):
        raise SourcePackageError("release output root is outside the repository boundary")

    destination = releases_root / version
    if destination.is_symlink():
        raise SourcePackageError("release output directory is a symlink")
    if destination.exists() and not destination.is_dir():
        raise SourcePackageError("release output path is not a directory")
    destination.mkdir(mode=0o700, exist_ok=True)
    if destination.is_symlink() or not destination.is_dir():
        raise SourcePackageError("release output path is not a real directory")
    canonical_destination = destination.resolve(strict=True)
    if (
        canonical_destination == canonical_root
        or canonical_destination.parent != canonical_root
        or not _under(canonical_root, canonical_destination)
    ):
        raise SourcePackageError("release output path escapes the release root")
    # A bind-mounted or otherwise remounted destination can retain a benign
    # lexical spelling while changing the physical namespace underneath the
    # release root.  Keep the ordinary release producer on the repository's
    # exact mount identity; the managed developer-package producer owns its
    # reserved namespace separately.
    try:
        try:
            from dev_storage_archive import mount_details
        except ModuleNotFoundError as exc:
            # The release helper is also loaded directly by the focused
            # contract tests, where scripts/dev/lite is not on sys.path.  Use
            # the repository-owned mount observer in that invocation too;
            # never silently fall back to lexical path checks.
            if exc.name != "dev_storage_archive":
                raise
            module_dir = str(Path(__file__).resolve().parent)
            if module_dir not in sys.path:
                sys.path.insert(0, module_dir)
            from dev_storage_archive import mount_details
        from dev_storage_fs import absolute_dir
        with absolute_dir(repo_root) as repo_fd, absolute_dir(canonical_root) as root_fd, absolute_dir(canonical_destination) as destination_fd:
            repo_mount = mount_details(repo_fd)["mount_identity"]
            root_mount = mount_details(root_fd)["mount_identity"]
            destination_mount = mount_details(destination_fd)["mount_identity"]
            if root_mount != repo_mount or destination_mount != root_mount:
                raise SourcePackageError("release output mount identity is not repository-owned")
    except SourcePackageError:
        raise
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SourcePackageError("release output mount identity is unresolved") from exc
    return canonical_destination


@dataclass(frozen=True)
class SelectedPath:
    relative: str
    path: Path
    mode: int


@dataclass(frozen=True)
class Selection:
    paths: tuple[SelectedPath, ...]
    archive_prefixes: tuple[str, ...]
    excluded_count: int
    missing_count: int
    worktree_state: str
    source_commit: str
    source_tree: str


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _run_git(repo_root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    result = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if check and result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()[:240]
        raise SourcePackageError(f"Git source identity command failed: {detail or args[0]}")
    return result


def _git_identity(repo_root: Path) -> tuple[str, str]:
    commit = _run_git(repo_root, "rev-parse", "HEAD").stdout.decode().strip()
    tree = _run_git(repo_root, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
    if not commit or not tree:
        raise SourcePackageError("Git source identity is incomplete")
    return commit, tree


def _git_worktree_state(repo_root: Path) -> str:
    tracked_dirty = _run_git(repo_root, "diff", "--quiet", "HEAD", "--", check=False).returncode != 0
    untracked = _run_git(
        repo_root,
        "ls-files",
        "--others",
        "--exclude-standard",
        "-z",
    ).stdout.split(b"\0")
    has_untracked = any(untracked)
    if tracked_dirty and has_untracked:
        return "dirty-tracked-and-untracked"
    if tracked_dirty:
        return "dirty-tracked"
    if has_untracked:
        return "untracked-only"
    return "clean"


def _git_tracked_modes(repo_root: Path) -> dict[str, str]:
    raw = _run_git(repo_root, "ls-files", "--stage", "-z").stdout
    modes: dict[str, str] = {}
    for record in raw.split(b"\0"):
        if not record:
            continue
        header, separator, path_bytes = record.partition(b"\t")
        fields = header.decode("ascii", "strict").split()
        relative = os.fsdecode(path_bytes)
        if not separator or len(fields) != 3 or not relative:
            raise SourcePackageError("Git tracked-path inventory is malformed")
        mode = fields[0]
        # An index entry can have multiple stages during an unresolved merge;
        # packaging such a worktree would make source identity ambiguous.
        if fields[2] != "0" or relative in modes:
            raise SourcePackageError(f"unmerged Git path cannot be packaged: {relative}")
        modes[relative] = mode
    return modes


def forbidden_path_reason(relative: str) -> str | None:
    """Return a stable reason when a source member is explicitly forbidden."""

    path = PurePosixPath(relative)
    if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
        return "unsafe-relative-path"
    if "\\" in relative:
        return "backslash-path"
    if any(part in FORBIDDEN_COMPONENTS for part in path.parts):
        return "local-or-generated-namespace"
    if path.name in FORBIDDEN_BASENAMES:
        return "private-credential-or-secret-config"
    if path.name.startswith(".env.") and path.name not in {".env.example", ".env.template"}:
        return "private-secret-environment"
    return None


def _under(root: Path, candidate: Path) -> bool:
    try:
        candidate.relative_to(root)
    except ValueError:
        return False
    return True


def _validate_worktree_path(repo_root: Path, relative: str, mode: str) -> Path | None:
    reason = forbidden_path_reason(relative)
    if reason:
        return None
    if mode == "120000":
        raise SourcePackageError(f"tracked symbolic link is not permitted: {relative}")
    if mode not in {"100644", "100755", "160000"}:
        raise SourcePackageError(f"unsupported Git mode {mode} for {relative}")
    if mode == "160000":
        raise SourcePackageError(f"Git submodule is not permitted in source archive: {relative}")

    candidate = repo_root.joinpath(*PurePosixPath(relative).parts)
    if candidate.is_symlink():
        raise SourcePackageError(f"worktree symbolic link is not permitted: {relative}")
    for parent in (candidate.parent, *candidate.parent.parents):
        if parent == repo_root.parent:
            break
        if parent.is_symlink():
            raise SourcePackageError(f"parent symbolic link is not permitted: {relative}")
        if parent != repo_root and os.path.ismount(parent):
            raise SourcePackageError(f"nested mount is not permitted: {relative}")
        if parent == repo_root:
            break
    if not candidate.exists():
        return None
    metadata = candidate.stat()
    if not stat.S_ISREG(metadata.st_mode):
        raise SourcePackageError(f"tracked path is not a regular file: {relative}")
    if metadata.st_dev != repo_root.stat().st_dev:
        raise SourcePackageError(f"tracked path crosses a filesystem boundary: {relative}")
    resolved = candidate.resolve(strict=True)
    if not _under(repo_root, resolved):
        raise SourcePackageError(f"tracked path escapes repository: {relative}")
    return candidate


def select_tracked_paths(
    repo_root: Path,
    *,
    prefixes: Sequence[str] = (".",),
    required_paths: Sequence[str] = (),
    source_identity: tuple[str, str] | None = None,
) -> Selection:
    repo_root = repo_root.resolve()
    if not repo_root.is_dir() or repo_root.is_symlink():
        raise SourcePackageError("repository root must be a real directory")
    current_commit, current_tree = _git_identity(repo_root)
    if source_identity is not None and source_identity != (current_commit, current_tree):
        raise SourcePackageError("requested source identity does not match the current Git revision")
    commit, tree = current_commit, current_tree
    modes = _git_tracked_modes(repo_root)
    tracked = [
        os.fsdecode(item)
        for item in _run_git(repo_root, "ls-files", "--cached", "-z").stdout.split(b"\0")
        if item
    ]
    normalized_prefixes = tuple(
        PurePosixPath(prefix).as_posix().rstrip("/") or "." for prefix in prefixes
    )

    def selected_by_prefix(path: str) -> bool:
        return any(
            prefix == "."
            or path == prefix
            or path.startswith(prefix + "/")
            for prefix in normalized_prefixes
        )

    selected: list[SelectedPath] = []
    excluded = 0
    missing = 0
    for relative in tracked:
        if not selected_by_prefix(relative):
            continue
        reason = forbidden_path_reason(relative)
        if reason:
            excluded += 1
            continue
        candidate = _validate_worktree_path(repo_root, relative, modes.get(relative, ""))
        if candidate is None:
            missing += 1
            continue
        selected.append(
            SelectedPath(
                relative=PurePosixPath(relative).as_posix(),
                path=candidate,
                mode=modes[relative],
            )
        )

    selected.sort(key=lambda item: item.relative)
    selected_names = {item.relative for item in selected}
    missing_required = [
        path
        for path in required_paths
        if path not in selected_names
    ]
    if missing_required:
        raise SourcePackageError(
            "required source members are absent from the approved selection: "
            + ", ".join(sorted(missing_required))
        )
    if not selected:
        raise SourcePackageError("approved source selection is empty")
    return Selection(
        paths=tuple(selected),
        archive_prefixes=normalized_prefixes,
        excluded_count=excluded,
        missing_count=missing,
        worktree_state=_git_worktree_state(repo_root),
        source_commit=commit,
        source_tree=tree,
    )


def _directory_members(
    selected: Iterable[SelectedPath],
    *,
    prefixes: Sequence[str] = (".",),
) -> list[str]:
    directories: set[str] = set()
    bounded_prefixes = tuple(
        PurePosixPath(prefix).as_posix().rstrip("/")
        for prefix in prefixes
        if prefix != "."
    )
    for item in selected:
        parts = PurePosixPath(item.relative).parts[:-1]
        for index in range(1, len(parts) + 1):
            directory = "/".join(parts[:index])
            if any(
                prefix == directory or prefix.startswith(directory + "/")
                for prefix in bounded_prefixes
            ):
                # Profile archives contain only directories at or below their
                # approved root; ancestor entries would blur the boundary for
                # consumers that inspect members literally.
                continue
            directories.add(directory)
    return sorted(directories)


def _tar_info(name: str, metadata: os.stat_result, *, directory: bool, size: int = 0) -> tarfile.TarInfo:
    info = tarfile.TarInfo(name)
    info.mode = stat.S_IMODE(metadata.st_mode)
    info.uid = 0
    info.gid = 0
    info.uname = ""
    info.gname = ""
    info.mtime = 0
    info.type = tarfile.DIRTYPE if directory else tarfile.REGTYPE
    info.size = 0 if directory else size
    info.pax_headers = {}
    return info


def _write_tar_archive(selection: Selection, temporary: Path, repo_root: Path) -> tuple[str, int, int]:
    selection_digest = hashlib.sha256()
    file_count = 0
    byte_count = 0
    repo_device = repo_root.stat().st_dev
    with temporary.open("wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w|", format=tarfile.PAX_FORMAT) as archive:
                for directory in _directory_members(
                    selection.paths,
                    prefixes=selection.archive_prefixes,
                ):
                    directory_path = repo_root.joinpath(*PurePosixPath(directory).parts)
                    if directory_path.is_symlink() or not directory_path.is_dir():
                        raise SourcePackageError(f"source directory is not a real directory: {directory}")
                    if directory_path.stat().st_dev != repo_device:
                        raise SourcePackageError(f"source directory crosses a filesystem boundary: {directory}")
                    archive.addfile(_tar_info(directory, directory_path.stat(), directory=True))

                for item in selection.paths:
                    before = item.path.stat()
                    digest = hashlib.sha256()
                    size = 0
                    with item.path.open("rb") as source:
                        info = _tar_info(item.relative, before, directory=False)
                        info.size = before.st_size
                        archive.addfile(info, source)
                        # The archive writer consumes the stream above.  Read
                        # the file separately only for the compact provenance
                        # digest; no member list or file contents are emitted.
                    with item.path.open("rb") as source:
                        for chunk in iter(lambda: source.read(1024 * 1024), b""):
                            digest.update(chunk)
                            size += len(chunk)
                    after = item.path.stat()
                    if (
                        before.st_size != after.st_size
                        or before.st_mtime_ns != after.st_mtime_ns
                        or stat.S_IMODE(before.st_mode) != stat.S_IMODE(after.st_mode)
                    ):
                        raise SourcePackageError(f"tracked source changed during archive creation: {item.relative}")
                    if size != before.st_size:
                        raise SourcePackageError(f"source size changed during archive creation: {item.relative}")
                    selection_digest.update(item.relative.encode("utf-8"))
                    selection_digest.update(b"\0")
                    selection_digest.update(digest.digest())
                    selection_digest.update(b"\n")
                    file_count += 1
                    byte_count += size
        raw.flush()
        os.fsync(raw.fileno())
    return selection_digest.hexdigest(), file_count, byte_count


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_member(name: str) -> str:
    if (not name or len(name) > 512 or "\\" in name or ":" in name or name.startswith("/")
            or any(ord(c) < 32 or ord(c) == 127 for c in name) or name.endswith("//")):
        raise SourcePackageError(f"archive member has an unsafe path: {name!r}")
    stripped = name.rstrip("/")
    if not stripped:
        raise SourcePackageError("archive contains an empty member path")
    parts = stripped.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise SourcePackageError(f"archive member has traversal or non-canonical path: {name!r}")
    normalized = posixpath.normpath(stripped)
    if normalized != stripped or normalized.startswith("../") or normalized == ".":
        raise SourcePackageError(f"archive member has a non-canonical path: {name!r}")
    return normalized


def _validate_member_names(
    members: Iterable[tuple[str, str]],
    *,
    required_paths: Sequence[str] = (),
    allowed_prefixes: Sequence[str] = (),
) -> dict[str, object]:
    normalized: dict[str, str] = {}
    folded: dict[str, str] = {}
    approved = {prefix.rstrip("/") for prefix in allowed_prefixes}
    approved_ancestor_directories: set[str] = set()
    for prefix in approved:
        parts = prefix.split("/")
        approved_ancestor_directories.update(
            "/".join(parts[:index]) for index in range(1, len(parts))
        )
    for raw_name, member_type in members:
        name = _normalize_member(raw_name)
        if name.casefold() in folded:
            raise SourcePackageError(f"archive contains duplicate normalized member: {name}")
        reason = forbidden_path_reason(name)
        if reason:
            raise SourcePackageError(f"archive contains forbidden member {name}: {reason}")
        in_approved_boundary = any(
            name == prefix or name.startswith(prefix + "/") for prefix in approved
        )
        if (
            approved
            and not in_approved_boundary
            and not (
                member_type == "directory"
                and name in approved_ancestor_directories
            )
        ):
            raise SourcePackageError(f"archive member is outside the approved profile: {name}")
        if member_type not in {"file", "directory"}:
            raise SourcePackageError(f"archive contains unsupported special member: {name}")
        normalized[name] = member_type
        folded[name.casefold()] = member_type

    for child in folded:
        parts = child.split("/")
        for index in range(1, len(parts)):
            if folded.get("/".join(parts[:index])) == "file":
                raise SourcePackageError("archive contains conflicting file or directory paths")

    required = set(required_paths)
    missing = sorted(path for path in required if path not in normalized or normalized[path] != "file")
    if missing:
        raise SourcePackageError("archive is missing required file members: " + ", ".join(missing))
    return {
        "member_count": len(normalized),
        "file_count": sum(value == "file" for value in normalized.values()),
        "directory_count": sum(value == "directory" for value in normalized.values()),
        "required_members": sorted(required),
    }


def validate_tar_archive(
    archive_path: Path,
    *,
    required_paths: Sequence[str] = (),
    allowed_prefixes: Sequence[str] = (),
) -> dict[str, object]:
    if not archive_path.is_file() or archive_path.is_symlink():
        raise SourcePackageError(f"archive is missing or is a symlink: {archive_path}")
    members: list[tuple[str, str]] = []
    try:
        with tarfile.open(archive_path, mode="r:*") as archive:
            for member in archive.getmembers():
                if member.issym() or member.islnk():
                    raise SourcePackageError(f"archive contains a symbolic or hard link: {member.name}")
                if member.isdir():
                    member_type = "directory"
                elif member.isfile():
                    member_type = "file"
                else:
                    member_type = "special"
                members.append((member.name, member_type))
    except (tarfile.TarError, OSError) as exc:
        raise SourcePackageError(f"unable to read source archive: {archive_path}") from exc
    result = _validate_member_names(
        members,
        required_paths=required_paths,
        allowed_prefixes=allowed_prefixes,
    )
    result.update({"archive": archive_path.name, "format": "tar"})
    return result


def _coordinated_contract():
    path = (Path(__file__).resolve().parents[3] /
            "pocket-lab-final-structure/runtime/api_fastapi/services/lite_release_package_profile.py")
    return runpy.run_path(str(path))


def validate_zip_archive(
    archive_path: Path,
    *,
    required_paths: Sequence[str] = (),
    allowed_prefixes: Sequence[str] = (),
    coordinated_profile: str | None = None,
) -> dict[str, object]:
    contract = _coordinated_contract()
    if not archive_path.is_file() or archive_path.is_symlink():
        raise SourcePackageError("archive is missing or is a symlink")
    if archive_path.stat().st_size > contract["MAX_SOURCE_BYTES"]:
        raise SourcePackageError("source archive size limit")
    if coordinated_profile is not None:
        required_paths = tuple(set(required_paths) | contract["required_members"](coordinated_profile))
        allowed_prefixes = contract["RUNTIME_PROFILE_ROOTS"]
    members: list[tuple[str, str]] = []
    try:
        with zipfile.ZipFile(archive_path) as archive:
            entries = archive.infolist()
            if not entries or len(entries) > contract["MAX_ENTRIES"]:
                raise SourcePackageError("source archive entry limit")
            expanded = 0
            for member in entries:
                mode = (member.external_attr >> 16) & 0o170000
                if (mode not in {0, stat.S_IFREG, stat.S_IFDIR}
                        or member.flag_bits & 1
                        or member.orig_filename != member.filename
                        or (member.is_dir() and (mode == stat.S_IFREG or member.file_size))
                        or (not member.is_dir() and mode == stat.S_IFDIR)):
                    raise SourcePackageError("ZIP contains an invalid or special member")
                expanded += member.file_size
                if member.file_size > contract["MAX_MEMBER_BYTES"] or expanded > contract["MAX_EXPANDED_BYTES"]:
                    raise SourcePackageError("source archive expansion limit")
                members.append((member.filename, "directory" if member.is_dir() else "file"))
            result = _validate_member_names(members, required_paths=required_paths, allowed_prefixes=allowed_prefixes)
            if coordinated_profile == contract["INSTALLABLE_RUNTIME_PROFILE"]:
                with archive.open(contract["DEPENDENCY_MANIFEST"]) as handle:
                    raw = handle.read(256 * 1024 + 1)
                if len(raw) > 256 * 1024 or not contract["valid_install_dependencies"](json.loads(raw)):
                    raise SourcePackageError("runtime dependency manifest invalid")
            if archive.testzip() is not None:
                raise SourcePackageError("source archive member CRC invalid")
    except SourcePackageError:
        raise
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, ValueError, KeyError) as exc:
        raise SourcePackageError("unable to validate source ZIP archive") from exc
    result.update({"archive": archive_path.name, "format": "zip", "profile": coordinated_profile})
    return result


def validate_coordinated_declaration(archive: Path, manifest: Path, profile: str, commit: str, tag: str):
    if manifest.is_symlink() or manifest.stat().st_size > 256 * 1024:
        raise SourcePackageError("invalid release manifest")
    payload = json.loads(manifest.read_bytes())
    declaration = payload.get("coordinated_source")
    expected = {"schema_version": 2, "artifact": "pocketlab-lite-source.zip",
                "sha256": _sha256(archive), "source_commit": commit, "profile": profile}
    if (not re.fullmatch(r"[0-9a-f]{40}", commit)
            or not tag or payload.get("source_commit") != commit
            or payload.get("release_tag") != tag or archive.name != expected["artifact"]
            or declaration != expected):
        raise SourcePackageError("coordinated source declaration mismatch")


def _profile(profile_name: str) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    if profile_name == "source":
        return (".",), REQUIRED_SOURCE_MEMBERS, ()
    if profile_name == "runtime":
        root = "pocket-lab-final-structure/runtime"
        return (root,), REQUIRED_RUNTIME_MEMBERS, (root,)
    if profile_name == "bootstrap":
        root = "pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched"
        return (
            root,
        ), REQUIRED_BOOTSTRAP_MEMBERS, (root,)
    if profile_name == "iac":
        root = "pocket-lab-final-structure/pocket-lab-iac-api-compatible"
        return (root,), (), (root,)
    if profile_name in {"coordinated", "runtime-review-v1", "runtime-install-v1"}:
        data = _coordinated_contract()
        profile = data["RUNTIME_PROFILE"] if profile_name == "coordinated" else profile_name
        return (), tuple(sorted(data["required_members"](profile))), data["RUNTIME_PROFILE_ROOTS"]
    raise SourcePackageError(f"unknown source archive profile: {profile_name}")


def _reject_symlink_components(path: Path) -> Path:
    """Reject a destination whose existing parent components are symlinks."""

    path = path.absolute()
    for candidate in (path, *path.parents):
        if candidate.exists() and candidate.is_symlink():
            raise SourcePackageError(f"release publication path contains a symlink: {candidate}")
        if candidate == candidate.anchor:
            break
    return path


@contextlib.contextmanager
def _destination_lock(output_path: Path):
    """Serialize publication for one exact output filename.

    The lock is deliberately adjacent to the destination and is not removed:
    it is a tiny coordination file, not a release artifact.  All existence
    checks and both final publications occur while the lock is held, so a
    later invocation cannot replace an earlier committed archive or
    provenance record.
    """

    lock_path = output_path.parent / f".{output_path.name}.lock"
    if lock_path.is_symlink():
        raise SourcePackageError(f"release publication lock is a symlink: {lock_path.name}")
    flags = os.O_CREAT | os.O_RDWR
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        descriptor = os.open(lock_path, flags, 0o600)
    except OSError as exc:
        raise SourcePackageError(f"unable to create release publication lock: {lock_path.name}") from exc
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def create_archive(
    repo_root: Path,
    output_path: Path,
    *,
    prefixes: Sequence[str] = (".",),
    required_paths: Sequence[str] = (),
    allowed_prefixes: Sequence[str] = (),
    provenance_path: Path | None = None,
    source_identity: tuple[str, str] | None = None,
) -> dict[str, object]:
    repo_root = repo_root.resolve()
    output_path = _reject_symlink_components(Path(output_path))
    if provenance_path is not None:
        provenance_path = _reject_symlink_components(Path(provenance_path))
        if provenance_path == output_path:
            raise SourcePackageError("archive and provenance paths must be distinct")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    _reject_symlink_components(output_path.parent)
    with _destination_lock(output_path):
        if output_path.exists() or output_path.is_symlink():
            raise SourcePackageError(f"refusing to replace existing release artifact: {output_path.name}")
        if provenance_path is not None and (provenance_path.exists() or provenance_path.is_symlink()):
            raise SourcePackageError(f"refusing to replace existing provenance: {provenance_path.name}")

        selection = select_tracked_paths(
            repo_root,
            prefixes=prefixes,
            required_paths=required_paths,
            source_identity=source_identity,
        )
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{output_path.name}.", suffix=".partial", dir=output_path.parent
        )
        os.close(descriptor)
        temporary = Path(temporary_name)
        provenance_temporary: Path | None = None
        provenance_published = False
        try:
            selection_digest, file_count, byte_count = _write_tar_archive(selection, temporary, repo_root)
            validation = validate_tar_archive(
                temporary,
                required_paths=required_paths,
                allowed_prefixes=allowed_prefixes,
            )
            archive_digest = _sha256(temporary)
            result: dict[str, object] = {
                "schema_version": ARCHIVE_SCHEMA,
                "artifact": output_path.name,
                "archive_sha256": archive_digest,
                "source_commit": selection.source_commit,
                "source_tree": selection.source_tree,
                "provenance_schema": SOURCE_PROVENANCE_SCHEMA,
                "worktree_state": selection.worktree_state,
                "selection": {
                    "prefixes": [str(prefix) for prefix in prefixes],
                    "selected_file_count": file_count,
                    "selected_byte_count": byte_count,
                    "excluded_tracked_count": selection.excluded_count,
                    "missing_deleted_tracked_count": selection.missing_count,
                    "selection_sha256": selection_digest,
                },
                "validation": validation,
                "created_at": _utc_now(),
                "repository": REPOSITORY,
            }
            if provenance_path is not None:
                provenance_path.parent.mkdir(parents=True, exist_ok=True)
                _reject_symlink_components(provenance_path.parent)
                descriptor, provenance_temporary_name = tempfile.mkstemp(
                    prefix=f".{provenance_path.name}.",
                    suffix=".partial",
                    dir=provenance_path.parent,
                )
                provenance_temporary = Path(provenance_temporary_name)
                try:
                    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                        json.dump(result, handle, indent=2, sort_keys=True)
                        handle.write("\n")
                        handle.flush()
                        os.fsync(handle.fileno())
                except BaseException:
                    provenance_temporary.unlink(missing_ok=True)
                    raise
                os.replace(provenance_temporary, provenance_path)
                provenance_temporary = None
                provenance_published = True
            os.replace(temporary, output_path)
            temporary = Path()
            return result
        except BaseException:
            if temporary.name:
                temporary.unlink(missing_ok=True)
            if provenance_temporary is not None:
                provenance_temporary.unlink(missing_ok=True)
            if provenance_published and provenance_path is not None and not output_path.exists():
                # The companion belongs to this invocation and is not useful
                # without its validated archive.  Historical artifacts are never
                # targeted because the final paths were refused above.
                provenance_path.unlink(missing_ok=True)
            raise


def _create_from_cli(args: argparse.Namespace) -> dict[str, object]:
    if args.command == "validate-output":
        destination = validate_release_output_directory(Path(args.repo_root), args.version)
        return {"output_directory": str(destination)}
    prefixes, required, allowed = _profile(args.profile)
    if args.command == "validate-zip":
        profile = _coordinated_contract()["RUNTIME_PROFILE"] if args.profile == "coordinated" else args.profile
        result = validate_zip_archive(
            Path(args.archive), required_paths=tuple(set(args.required) | set(required)),
            allowed_prefixes=allowed, coordinated_profile=profile,
        )
        association = (args.manifest, args.source_commit, args.release_tag)
        if any(association):
            if not all(association):
                raise SourcePackageError("incomplete coordinated declaration inputs")
            validate_coordinated_declaration(Path(args.archive), Path(args.manifest), profile,
                                             args.source_commit, args.release_tag)
        return result
    if args.command == "validate":
        return validate_tar_archive(
            Path(args.archive),
            required_paths=tuple(args.required or required),
            allowed_prefixes=tuple(args.allowed_prefix or allowed),
        )
    return create_archive(
        Path(args.repo_root),
        Path(args.output),
        prefixes=tuple(args.prefix or prefixes),
        required_paths=tuple(args.required or required),
        allowed_prefixes=allowed,
        provenance_path=Path(args.provenance) if args.provenance else None,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    create = subparsers.add_parser("create", help="create and validate a tracked-worktree tar.gz archive")
    create.add_argument("--profile", choices=("source", "runtime", "bootstrap", "iac"), default="source")
    create.add_argument("--repo-root", default=".")
    create.add_argument("--output", required=True)
    create.add_argument("--provenance")
    create.add_argument("--prefix", action="append")
    create.add_argument("--required", action="append")

    validate = subparsers.add_parser("validate", help="validate a tar.gz source archive")
    validate.add_argument("--profile", choices=("source", "runtime", "bootstrap", "iac"), default="source")
    validate.add_argument("--archive", required=True)
    validate.add_argument("--required", action="append")
    validate.add_argument("--allowed-prefix", action="append")

    validate_zip = subparsers.add_parser("validate-zip", help="validate a coordinated source ZIP")
    validate_zip.add_argument("--profile", choices=("coordinated", "runtime-review-v1", "runtime-install-v1"), required=True)
    validate_zip.add_argument("--archive", required=True)
    validate_zip.add_argument("--required", action="append", default=[])
    validate_zip.add_argument("--manifest")
    validate_zip.add_argument("--source-commit")
    validate_zip.add_argument("--release-tag")

    validate_output = subparsers.add_parser(
        "validate-output",
        help="validate and create a contained release dry-run output directory",
    )
    validate_output.add_argument("--repo-root", default=".")
    validate_output.add_argument("--version", required=True)

    args = parser.parse_args(argv)
    try:
        result = _create_from_cli(args)
    except (SourcePackageError, OSError, ValueError, KeyError) as exc:
        print(f"ERROR release source package: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
