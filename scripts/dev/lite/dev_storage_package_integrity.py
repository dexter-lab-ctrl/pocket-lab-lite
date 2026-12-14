"""Verify managed package bytes against a pinned Git tree, without extraction.

This check is deliberately confined to the managed developer producer. Release
packaging and dist.zip publication are unchanged. A matching tree does not
establish sensitivity or reference closure.
"""
from __future__ import annotations

import hashlib
import os
import re
import selectors
import subprocess
import tarfile
import time

import dev_storage_policy as p
import dev_storage_observation as observation
from dev_storage_fs import hash_fd, open_member, stat_key
import release_source_package as package

MAX_TREE_METADATA = 32 * 1024 * 1024
MAX_MEMBERS = 100_000
MAX_BYTES = 4 * 1024**3
SECONDS = 600


def _git(repo, *args, limit=MAX_TREE_METADATA):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
    # Bound retained metadata during collection, not after an unbounded
    # subprocess.run(..., stdout=PIPE) allocation.
    deadline = time.monotonic() + observation.remaining(30)
    result = bytearray()
    with subprocess.Popen(["git", "-C", str(repo), *args], env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          stdin=subprocess.DEVNULL) as child:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(child.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise p.PolicyError("P4_PACKAGE_GIT_TREE_UNAVAILABLE")
                    block = os.read(child.stdout.fileno(), min(65536, limit - len(result) + 1))
                    if not block:
                        break
                    result.extend(block)
                    if len(result) > limit:
                        raise p.PolicyError("P4_PACKAGE_GIT_TREE_UNAVAILABLE")
            if child.wait(timeout=max(0.001, deadline - time.monotonic())):
                raise p.PolicyError("P4_PACKAGE_GIT_TREE_UNAVAILABLE")
        except subprocess.TimeoutExpired as exc:
            raise p.PolicyError("P4_PACKAGE_GIT_TREE_UNAVAILABLE") from exc
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)
    return bytes(result)


def expected_members(repo, commit, tree):
    if not all(isinstance(x, str) and re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", x)
               for x in (commit, tree)) or len(commit) != len(tree):
        raise p.PolicyError("P4_PACKAGE_SOURCE_IDENTITY_INVALID")
    if _git(repo, "rev-parse", commit + "^{tree}").decode().strip() != tree:
        raise p.PolicyError("P4_PACKAGE_SOURCE_CHANGED")
    raw = _git(repo, "ls-tree", "-r", "-z", "--full-tree", tree)
    files, directories, folded = {}, set(), set()
    excluded = 0
    for item in raw.split(b"\0"):
        observation.tick()
        if not item:
            continue
        header, sep, name = item.partition(b"\t")
        if not sep:
            raise p.PolicyError("P4_PACKAGE_GIT_TREE_INVALID")
        mode, kind, oid = header.decode("ascii").split()
        name = name.decode("utf-8")
        if package.forbidden_path_reason(name):
            excluded += 1
            continue
        if (package._normalize_member(name) != name or kind != "blob"
                or mode not in {"100644", "100755"} or len(oid) != len(tree)
                or not re.fullmatch(r"[a-f0-9]+", oid) or name.casefold() in folded):
            raise p.PolicyError("P4_PACKAGE_GIT_TREE_INVALID")
        files[name] = (mode, oid)
        folded.add(name.casefold())
        parts = name.split("/")
        directories.update("/".join(parts[:i]) for i in range(1, len(parts)))
        if len(files) + len(directories) > MAX_MEMBERS:
            raise p.PolicyError("P4_PACKAGE_MEMBER_LIMIT")
    if not files:
        raise p.PolicyError("P4_PACKAGE_GIT_TREE_INVALID")
    return files, directories, excluded


def verify_archive(repo, directory_fd, filename, provenance):
    commit, tree = provenance["source_commit"], provenance["source_tree"]
    files, directories, excluded = expected_members(repo, commit, tree)
    deadline = time.monotonic() + observation.remaining(SECONDS)
    digests, seen_dirs = {}, set()
    total = 0
    with open_member(directory_fd, filename) as fd:
        before = os.fstat(fd)
        if before.st_nlink != 1:
            raise p.PolicyError("P4_PACKAGE_ARCHIVE_LINK")
        if hash_fd(fd, MAX_BYTES, seconds=SECONDS) != provenance["archive_sha256"]:
            raise p.PolicyError("P4_PACKAGE_ARCHIVE_CHANGED")
        with os.fdopen(os.dup(fd), "rb") as stream:
            with tarfile.open(fileobj=stream, mode="r|gz") as archive:
                for member in archive:
                    if time.monotonic() > deadline:
                        raise p.PolicyError("P4_PACKAGE_VERIFICATION_BUDGET")
                    name = package._normalize_member(member.name)
                    if (member.name.rstrip("/") if member.isdir() else member.name) != name:
                        raise p.PolicyError("P4_PACKAGE_ARCHIVE_SELECTION_CHANGED")
                    if member.sparse is not None:
                        raise p.PolicyError("P4_PACKAGE_ARCHIVE_SELECTION_CHANGED")
                    if member.isdir():
                        if name not in directories or name in seen_dirs or member.size:
                            raise p.PolicyError("P4_PACKAGE_ARCHIVE_SELECTION_CHANGED")
                        seen_dirs.add(name)
                        continue
                    if (not member.isfile() or name not in files or name in digests
                            or member.size < 0 or member.size > MAX_BYTES - total):
                        raise p.PolicyError("P4_PACKAGE_ARCHIVE_SELECTION_CHANGED")
                    mode, oid = files[name]
                    if bool(member.mode & 0o111) != (mode == "100755") or member.mode & 0o7000:
                        raise p.PolicyError("P4_PACKAGE_ARCHIVE_MODE_CHANGED")
                    blob = hashlib.new("sha1" if len(oid) == 40 else "sha256")
                    blob.update(f"blob {member.size}\0".encode("ascii"))
                    content = hashlib.sha256()
                    source = archive.extractfile(member)
                    if source is None:
                        raise p.PolicyError("P4_PACKAGE_ARCHIVE_SELECTION_CHANGED")
                    count = 0
                    with source:
                        while True:
                            data = source.read(1024 * 1024)
                            if not data:
                                break
                            count += len(data)
                            if count > member.size or time.monotonic() > deadline:
                                raise p.PolicyError("P4_PACKAGE_VERIFICATION_BUDGET")
                            blob.update(data)
                            content.update(data)
                    if count != member.size or blob.hexdigest() != oid:
                        raise p.PolicyError("P4_PACKAGE_GIT_BLOB_CHANGED")
                    total += count
                    digests[name] = content.digest()
        if stat_key(before) != stat_key(os.fstat(fd)):
            raise p.PolicyError("P4_PACKAGE_ARCHIVE_CHANGED")
        with open_member(directory_fd, filename) as current:
            if stat_key(before) != stat_key(os.fstat(current)):
                raise p.PolicyError("P4_PACKAGE_ARCHIVE_CHANGED")
    if set(digests) != set(files) or seen_dirs != directories:
        raise p.PolicyError("P4_PACKAGE_ARCHIVE_SELECTION_CHANGED")
    selection = hashlib.sha256()
    for name in sorted(digests):
        selection.update(name.encode("utf-8") + b"\0" + digests[name] + b"\n")
    expected = {"prefixes": ["."], "selected_file_count": len(files),
                "selected_byte_count": total, "excluded_tracked_count": excluded,
                "missing_deleted_tracked_count": 0,
                "selection_sha256": selection.hexdigest()}
    if provenance["selection"] != expected:
        raise p.PolicyError("P4_PACKAGE_PROVENANCE_CHANGED")
