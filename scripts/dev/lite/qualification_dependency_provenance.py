#!/usr/bin/env python3
"""Small, read-only dependency provenance owner for QTC.

Python distributions installed by Debian/Ubuntu intentionally do not always
carry wheel ``RECORD`` files.  This module accepts that layout only when the
fixed system interpreter can bind the distribution to a root-owned dpkg
inventory and to the exact bytes currently installed on disk.  It never
installs packages, imports the target package, or treats a package version as
file-integrity evidence.
"""
from __future__ import annotations

import base64
import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


DPKG_QUERY = Path("/usr/bin/dpkg-query")
DPKG_DB = Path("/var/lib/dpkg")
SYSTEM_ROOT = Path("/usr")
PROVENANCE_VERSION = "pocketlab-lite.qtc-dependency-provenance/v1"


class ProvenanceError(ValueError):
    pass


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            while chunk := stream.read(128 * 1024):
                digest.update(chunk)
    except OSError as exc:
        raise ProvenanceError("DEPENDENCY_FILE_UNAVAILABLE") from exc
    return digest.hexdigest()


def _safe_metadata_file(path: Path) -> bytes:
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
            raise ProvenanceError("DEPENDENCY_PACKAGE_METADATA_CUSTODY_INVALID")
        return path.read_bytes()
    except ProvenanceError:
        raise
    except OSError as exc:
        raise ProvenanceError("DEPENDENCY_PACKAGE_METADATA_UNAVAILABLE") from exc


def _ancestor_custody(path: Path, *, owner: int) -> list[dict]:
    """Record the fixed ancestor chain without accepting writable parents."""
    observed = []
    current = path if path.is_dir() else path.parent
    while True:
        try:
            info = current.lstat()
        except OSError as exc:
            raise ProvenanceError("DEPENDENCY_ANCESTOR_CUSTODY_INVALID") from exc
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in {0, owner}
                or stat.S_IMODE(info.st_mode) & 0o022):
            raise ProvenanceError("DEPENDENCY_ANCESTOR_CUSTODY_INVALID")
        observed.append({"path": str(current), "uid": info.st_uid,
                         "mode": stat.S_IMODE(info.st_mode)})
        if current == current.parent:
            break
        current = current.parent
    return list(reversed(observed))


def _run(*args: str) -> str:
    if not DPKG_QUERY.is_file() or DPKG_QUERY.is_symlink():
        raise ProvenanceError("DEPENDENCY_PACKAGE_MANAGER_UNAVAILABLE")
    try:
        result = subprocess.run(
            [str(DPKG_QUERY), *args], check=True, timeout=10,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True,
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ProvenanceError("DEPENDENCY_PACKAGE_MANAGER_UNAVAILABLE") from exc
    return result.stdout


def _package_name(value: str) -> str:
    # dpkg-query -S may print an architecture qualifier before the colon that
    # separates the package name from the path.
    candidate = value.split(": ", 1)[0].strip()
    return candidate.split(":", 1)[0]


def _distribution_metadata_path(distribution: importlib.metadata.Distribution) -> Path:
    candidate = Path(str(getattr(distribution, "_path", "")))
    if candidate.is_absolute() and candidate.is_dir():
        return candidate
    location = Path(distribution.locate_file(""))
    name = distribution.metadata.get("Name", "")
    normalized = re.sub(r"[-]+", "_", name).casefold()
    matches = sorted(path for path in location.glob("*.dist-info")
                     if re.sub(r"[-]+", "_", path.name.split("-", 1)[0]).casefold()
                     == normalized)
    if len(matches) != 1:
        raise ProvenanceError("DEPENDENCY_METADATA_PATH_UNSUPPORTED")
    return matches[0]


def _record_identity(name: str, distribution: importlib.metadata.Distribution) -> tuple[dict, dict]:
    record = distribution.read_text("RECORD") or ""
    if not record.strip():
        raise ProvenanceError("DEPENDENCY_RECORD_UNAVAILABLE")
    location = Path(distribution.locate_file("" )).resolve(strict=True)
    roots = {Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve()}
    if not any(location.is_relative_to(root) for root in roots):
        raise ProvenanceError("DEPENDENCY_PATH_UNSUPPORTED")
    rows = list(csv.reader(record.splitlines()))
    if not rows:
        raise ProvenanceError("DEPENDENCY_RECORD_INVALID")
    files = []
    for row in rows:
        if not row or not row[0] or row[0].startswith("/") or ".." in Path(row[0]).parts:
            raise ProvenanceError("DEPENDENCY_RECORD_PATH_INVALID")
        path = Path(distribution.locate_file(row[0]))
        try:
            info = path.lstat()
            resolved = path.resolve(strict=True)
        except OSError as exc:
            raise ProvenanceError("DEPENDENCY_FILE_UNAVAILABLE") from exc
        if (path.is_symlink() or not resolved.is_relative_to(location)
                or not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
            raise ProvenanceError("DEPENDENCY_CUSTODY_INVALID")
        declared_hash = row[1] if len(row) > 1 else ""
        declared_size = row[2] if len(row) > 2 else ""
        actual = _sha256_file(resolved)
        if declared_hash:
            algorithm, separator, encoded = declared_hash.partition("=")
            if algorithm != "sha256" or not separator:
                raise ProvenanceError("DEPENDENCY_RECORD_HASH_UNSUPPORTED")
            expected = base64.urlsafe_b64encode(bytes.fromhex(actual)).decode("ascii").rstrip("=")
            if encoded != expected:
                raise ProvenanceError("DEPENDENCY_RECORD_HASH_MISMATCH")
        if declared_size and (not declared_size.isdigit() or int(declared_size) != info.st_size):
            raise ProvenanceError("DEPENDENCY_RECORD_SIZE_MISMATCH")
        files.append({"path": row[0], "sha256": actual, "size": info.st_size})
    provenance = {
        "schema_version": PROVENANCE_VERSION,
        "kind": "python-record",
        "distribution": name,
        "location": str(location),
        "record_sha256": hashlib.sha256(record.encode("utf-8")).hexdigest(),
        "files": sorted(files, key=lambda item: item["path"]),
        "trusted_roots": sorted(str(root) for root in roots),
        "ancestor_custody": _ancestor_custody(location, owner=0),
    }
    identity = {"name": name, "version": distribution.version,
                "provenance": provenance, "interpreter": "/usr/bin/python3"}
    return {"name": name, "version": distribution.version, "digest": _digest(identity)}, provenance


def _dependency_closure(package: str) -> list[dict]:
    pending = [package]
    seen: set[str] = set()
    result = []
    while pending:
        current = pending.pop(0)
        if current in seen:
            continue
        seen.add(current)
        raw = _run("-W", "-f=${Package}\t${Version}\t${Architecture}\t${Status}\t${Depends}\n", current)
        row = raw.rstrip("\n").split("\t", 4)
        if len(row) != 5 or row[3] != "install ok installed":
            raise ProvenanceError("DEPENDENCY_PACKAGE_NOT_INSTALLED")
        result.append({"package": row[0].split(":", 1)[0], "version": row[1],
                       "architecture": row[2], "status": row[3]})
        depends = row[4]
        for expression in depends.split(",") if depends else []:
            alternatives = expression.strip().split("|")
            chosen = None
            for alternative in alternatives:
                candidate = re.sub(r"\s*\(.*\)$", "", alternative.strip())
                candidate = candidate.split(":", 1)[0]
                if candidate and candidate not in seen:
                    try:
                        check = _run("-W", "-f=${Status}", candidate)
                    except ProvenanceError:
                        continue
                    if check == "install ok installed":
                        chosen = candidate
                        break
            if chosen and chosen not in seen:
                pending.append(chosen)
        if len(result) > 128:
            raise ProvenanceError("DEPENDENCY_CLOSURE_LIMIT")
    return sorted(result, key=lambda item: item["package"])


def _dpkg_identity(name: str, distribution: importlib.metadata.Distribution) -> tuple[dict, dict]:
    metadata_path = _distribution_metadata_path(distribution) / "METADATA"
    owner_output = _run("-S", "--", str(metadata_path))
    owners = {_package_name(line) for line in owner_output.splitlines() if line.strip()}
    if len(owners) != 1:
        raise ProvenanceError("DEPENDENCY_PACKAGE_OWNER_AMBIGUOUS")
    package = owners.pop()
    status_output = _run("-W", "-f=${Package}\t${Version}\t${Architecture}\t${Status}\n", package)
    status = status_output.rstrip("\n").split("\t")
    if len(status) != 4 or status[3] != "install ok installed":
        raise ProvenanceError("DEPENDENCY_PACKAGE_NOT_INSTALLED")
    inventory_output = _run("-L", package)
    files = []
    for raw in inventory_output.splitlines():
        value = raw.strip()
        if not value or value in {"/", "/."} or value.endswith("/"):
            continue
        path = Path(value)
        if not path.is_absolute() or not path.is_relative_to(SYSTEM_ROOT):
            raise ProvenanceError("DEPENDENCY_PACKAGE_PATH_UNSUPPORTED")
        try:
            info = path.lstat()
        except OSError as exc:
            raise ProvenanceError("DEPENDENCY_PACKAGE_FILE_UNAVAILABLE") from exc
        if stat.S_ISDIR(info.st_mode):
            continue
        if path.is_symlink() or not stat.S_ISREG(info.st_mode):
            raise ProvenanceError("DEPENDENCY_PACKAGE_FILE_TYPE_UNSUPPORTED")
        if (info.st_uid != 0 or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) & 0o022):
            raise ProvenanceError("DEPENDENCY_PACKAGE_FILE_CUSTODY_INVALID")
        files.append({"path": str(path), "sha256": _sha256_file(path), "size": info.st_size})
    if not files:
        raise ProvenanceError("DEPENDENCY_PACKAGE_INVENTORY_EMPTY")
    info_files = {}
    for suffix in (".list", ".md5sums"):
        path = DPKG_DB / "info" / (package + suffix)
        raw = _safe_metadata_file(path)
        info_files[suffix[1:]] = {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
                                  "size": len(raw)}
    provenance = {
        "schema_version": PROVENANCE_VERSION,
        "kind": "os-dpkg-file-inventory",
        "package": package,
        "installed_version": status[1],
        "architecture": status[2],
        "status": status[3],
        "distribution": name,
        "location": str(Path(distribution.locate_file("")).resolve(strict=True)),
        "package_files": sorted(files, key=lambda item: item["path"]),
        "package_inventory_sha256": hashlib.sha256(inventory_output.encode("utf-8")).hexdigest(),
        "dpkg_metadata": info_files,
        "dependency_closure": _dependency_closure(package),
        "ancestor_custody": _ancestor_custody(Path("/usr"), owner=0),
    }
    identity = {"name": name, "version": distribution.version,
                "provenance": provenance, "interpreter": "/usr/bin/python3"}
    return {"name": name, "version": distribution.version, "digest": _digest(identity)}, provenance


def collect_local(name: str) -> dict:
    """Collect one identity using the interpreter that imports this module."""
    try:
        distribution = importlib.metadata.distribution(name)
    except importlib.metadata.PackageNotFoundError as exc:
        raise ProvenanceError("DEPENDENCY_NOT_INSTALLED:" + name) from exc
    try:
        identity, provenance = _record_identity(name, distribution)
        return {"identity": identity, "provenance": provenance}
    except ProvenanceError as record_error:
        try:
            identity, provenance = _dpkg_identity(name, distribution)
            return {"identity": identity, "provenance": provenance}
        except ProvenanceError as dpkg_error:
            raise ProvenanceError(str(dpkg_error) or str(record_error)) from dpkg_error


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(2)
    print(json.dumps(collect_local(sys.argv[1]), sort_keys=True,
                     separators=(",", ":")))
