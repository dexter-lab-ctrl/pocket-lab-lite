#!/usr/bin/env python3
"""Optional source-only SBOM publication; digest association, not attestation."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

from release_source_package import (
    REQUIRED_SOURCE_MEMBERS, ARCHIVE_SCHEMA, SOURCE_PROVENANCE_SCHEMA,
    REPOSITORY, SourcePackageError, _destination_lock, _reject_symlink_components,
    _sha256, validate_tar_archive,
)

MAX_SBOM = 64 * 1024 * 1024
MAX_METADATA = 4 * 1024 * 1024
EVIDENCE_SCHEMA = "pocketlab-lite.source-sbom-association/v1"


class OptionalCatalogError(ValueError):
    """A catalog failure that may be recorded for an optional SBOM lane."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def bounded_json(path, limit):
    if path.is_symlink() or not path.is_file():
        raise ValueError("metadata file missing or unsafe")
    with path.open("rb") as handle:
        raw = handle.read(limit + 1)
    if not raw or len(raw) > limit:
        raise ValueError("metadata size invalid")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate metadata key")
            result[key] = value
        return result
    def invalid_constant(_):
        raise ValueError("invalid JSON constant")
    value = json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)
    if not isinstance(value, dict):
        raise ValueError("metadata must be an object")
    return value


def source_coverage(archive):
    """Minimal observed dependency discovery, not production completeness."""
    groups = {}
    with tarfile.open(archive, "r:gz") as source:
        def read(name):
            member = source.getmember(name)
            if not member.isfile() or member.size > MAX_METADATA:
                raise ValueError("source metadata invalid")
            with source.extractfile(member) as stream:
                return stream.read(MAX_METADATA + 1)
        package = json.loads(read("package.json"))
        npm = set(package.get("dependencies", {})) | set(package.get("devDependencies", {}))
        if npm:
            groups["npm"] = {name.casefold() for name in npm}
        try:
            req = read("pocket-lab-final-structure/runtime/requirements.txt").decode()
        except KeyError:
            req = ""
        python = set()
        for line in req.splitlines():
            match = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9_.-]*)\s*(?:\[[^]]+\])?\s*(?:[<>=!~]|$)", line)
            if match:
                python.add(normalize(match.group(1)))
        if python:
            groups["python"] = python
    return groups


def normalize(name):
    return re.sub(r"[-_.]+", "-", name.casefold())


def validate_spdx(document, groups, expected=()):
    if not isinstance(document, dict) or document.get("spdxVersion") not in {"SPDX-2.2", "SPDX-2.3"}:
        raise ValueError("unsupported SPDX version")
    if (document.get("SPDXID") != "SPDXRef-DOCUMENT"
            or not isinstance(document.get("name"), str) or not document["name"]
            or not isinstance(document.get("documentNamespace"), str) or not document["documentNamespace"]
            or document.get("dataLicense") != "CC0-1.0"):
        raise ValueError("invalid SPDX document identity")
    creation = document.get("creationInfo")
    if not isinstance(creation, dict) or not isinstance(creation.get("created"), str):
        raise ValueError("invalid SPDX creation metadata")
    creators = creation.get("creators")
    if not isinstance(creators, list):
        raise ValueError("missing SPDX creators")
    versions = [m.group(1) for value in creators if isinstance(value, str)
                if (m := re.fullmatch(r"Tool: syft-([0-9][A-Za-z0-9.+-]{0,63})", value, re.I))]
    if len(versions) != 1:
        raise ValueError("missing or ambiguous Syft creator")
    packages = document.get("packages")
    relationships = document.get("relationships")
    if not isinstance(packages, list) or not packages or not isinstance(relationships, list) or not relationships:
        raise ValueError("missing SPDX packages or relationships")
    identifiers = {"SPDXRef-DOCUMENT"}
    catalog = set()
    names = set()
    for package in packages:
        if not isinstance(package, dict):
            raise ValueError("invalid SPDX package")
        name, identifier = package.get("name"), package.get("SPDXID")
        if (not isinstance(name, str) or not name or not isinstance(identifier, str)
                or not identifier.startswith("SPDXRef-") or identifier in identifiers):
            raise ValueError("invalid SPDX package identity")
        identifiers.add(identifier)
        version = package.get("versionInfo")
        if version is not None and (not isinstance(version, str) or not version):
            raise ValueError("invalid package version")
        if version:
            names.add(name.casefold())
            catalog.add((normalize(name), version))
    for file in document.get("files", []):
        if not isinstance(file, dict) or not isinstance(file.get("SPDXID"), str) or file["SPDXID"] in identifiers:
            raise ValueError("invalid SPDX file identity")
        identifiers.add(file["SPDXID"])
    for relation in relationships:
        if (not isinstance(relation, dict) or not isinstance(relation.get("relationshipType"), str)
                or relation.get("spdxElementId") not in identifiers
                or relation.get("relatedSpdxElement") not in identifiers | {"NONE", "NOASSERTION"}):
            raise ValueError("invalid SPDX relationship")
    coverage = {}
    for group, declared in sorted(groups.items()):
        observed = ({normalize(n) for n in names} if group == "python" else names) & declared
        coverage[group] = {"declared_count": len(declared), "observed_count": len(observed)}
        if not observed:
            raise ValueError("declared dependency coverage missing")
    if expected and not {(normalize(n), v) for n, v in expected} <= catalog:
        raise ValueError("expected dependency identity missing")
    if not groups and not expected:
        raise ValueError("dependency coverage contract missing")
    return versions[0], coverage


def atomic_record(path, payload):
    fd, raw = tempfile.mkstemp(prefix=".sbom-evidence-", suffix=".partial", dir=path.parent)
    temp = Path(raw)
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(payload, handle, sort_keys=True, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp, path)  # no-clobber publication
    finally:
        temp.unlink(missing_ok=True)


def generate(archive, provenance, *, expected=(), required=False,
             syft_path=None, temporary_dir=None):
    archive = _reject_symlink_components(archive)
    provenance = _reject_symlink_components(provenance)
    output = archive.parent / "sbom.spdx.json"
    evidence = archive.parent / "sbom-association.json"
    with _destination_lock(output):
        if any(p.exists() or p.is_symlink() for p in (output, evidence)):
            raise SourcePackageError("SBOM destination conflict")
        validate_tar_archive(archive, required_paths=REQUIRED_SOURCE_MEMBERS)
        source = bounded_json(provenance, MAX_METADATA)
        digest = _sha256(archive)
        if (source.get("schema_version") != ARCHIVE_SCHEMA
                or source.get("provenance_schema") != SOURCE_PROVENANCE_SCHEMA
                or source.get("repository") != REPOSITORY
                or source.get("artifact") != archive.name
                or source.get("archive_sha256") != digest
                or source.get("selection", {}).get("prefixes") != ["."]
                or not re.fullmatch(r"[0-9a-f]{40,64}", source.get("source_commit", ""))
                or not re.fullmatch(r"[0-9a-f]{40,64}", source.get("source_tree", ""))):
            raise SourcePackageError("source provenance mismatch")
        record = {"schema_version": EVIDENCE_SCHEMA, "source_archive": archive.name,
                  "source_sha256": digest, "source_commit": source["source_commit"],
                  "source_tree": source["source_tree"], "worktree_state": source.get("worktree_state"),
                  "source_profile": "source", "source_mode": "file",
                  "production_coverage": "UNQUALIFIED_P7", "signed_attestation": False}
        executable = (str(Path(syft_path)) if syft_path is not None
                      else shutil.which("syft"))
        if executable is None:
            atomic_record(evidence, {**record, "status": "skipped", "reason": "SYFT_UNAVAILABLE"})
            if required:
                raise SourcePackageError("required Syft unavailable")
            return "skipped"
        scratch = Path(temporary_dir) if temporary_dir is not None else archive.parent
        fd, raw = tempfile.mkstemp(prefix=".sbom-", suffix=".partial", dir=scratch)
        temp = Path(raw)
        published = False
        try:
            try:
                groups = source_coverage(archive)
            except (OSError, ValueError, TypeError, KeyError, tarfile.TarError) as exc:
                raise OptionalCatalogError("SOURCE_COVERAGE_INVALID") from exc
            with os.fdopen(fd, "wb") as handle:
                fd = None
                try:
                    child_env = os.environ.copy()
                    if temporary_dir is not None:
                        child_env.update({"TMPDIR": str(scratch), "TMP": str(scratch),
                                          "TEMP": str(scratch)})
                    result = subprocess.run([executable, "file:" + str(archive), "-o", "spdx-json"],
                                            stdout=handle, stderr=subprocess.DEVNULL,
                                            timeout=300, check=False, env=child_env)
                except (OSError, subprocess.SubprocessError) as exc:
                    raise OptionalCatalogError("SYFT_EXECUTION_FAILED") from exc
                handle.flush()
                os.fsync(handle.fileno())
            if result.returncode:
                raise OptionalCatalogError("SYFT_NONZERO_EXIT")
            try:
                document = bounded_json(temp, MAX_SBOM)
                version, coverage = validate_spdx(document, groups, expected)
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                reason = {
                    "declared dependency coverage missing": "DEPENDENCY_COVERAGE_MISSING",
                    "expected dependency identity missing": "EXPECTED_DEPENDENCY_MISSING",
                }.get(str(exc), "SPDX_INVALID")
                raise OptionalCatalogError(reason) from exc
            if _sha256(archive) != digest or bounded_json(provenance, MAX_METADATA) != source:
                raise SourcePackageError("source association changed")
            sbom_digest = _sha256(temp)
            try:
                os.link(temp, output)
                published = True
                atomic_record(evidence, {**record, "status": "validated_structural_and_bounded_coverage",
                                         "sbom_artifact": output.name, "sbom_sha256": sbom_digest,
                                         "syft_version": version, "spdx_version": document["spdxVersion"],
                                         "coverage": coverage})
            except OSError as exc:
                raise SourcePackageError("SBOM publication failed") from exc
            return "validated"
        except OptionalCatalogError as exc:
            if published:
                output.unlink()
            atomic_record(evidence, {**record, "status": "failed", "reason": exc.reason})
            if required:
                raise SourcePackageError("required SBOM catalog failed: " + exc.reason) from exc
            return "failed"
        except SourcePackageError:
            if published:
                output.unlink(missing_ok=True)
                atomic_record(evidence, {**record, "status": "failed", "reason": "PUBLICATION_FAILED"})
            raise
        finally:
            if fd is not None:
                os.close(fd)
            temp.unlink(missing_ok=True)


def verify_association(archive, provenance):
    """Re-admit the exact publication pair before checksum selection."""
    archive = _reject_symlink_components(archive)
    provenance = _reject_symlink_components(provenance)
    output = archive.parent / "sbom.spdx.json"
    record = bounded_json(archive.parent / "sbom-association.json", MAX_METADATA)
    source = bounded_json(provenance, MAX_METADATA)
    digest = _sha256(archive)
    if (record.get("schema_version") != EVIDENCE_SCHEMA
            or source.get("schema_version") != ARCHIVE_SCHEMA
            or source.get("provenance_schema") != SOURCE_PROVENANCE_SCHEMA
            or source.get("repository") != REPOSITORY
            or source.get("artifact") != archive.name
            or source.get("archive_sha256") != digest
            or record.get("source_archive") != archive.name
            or record.get("source_sha256") != digest
            or record.get("source_commit") != source.get("source_commit")
            or record.get("source_tree") != source.get("source_tree")
            or record.get("worktree_state") != source.get("worktree_state")
            or record.get("source_profile") != "source"
            or record.get("source_mode") != "file"
            or record.get("signed_attestation") is not False
            or record.get("production_coverage") != "UNQUALIFIED_P7"):
        raise SourcePackageError("SBOM source association mismatch")
    if record.get("status") == "skipped":
        if record.get("reason") != "SYFT_UNAVAILABLE" or output.exists() or output.is_symlink():
            raise SourcePackageError("invalid skipped SBOM publication")
        return "skipped"
    if record.get("status") == "failed":
        reason = record.get("reason")
        if (output.exists() or output.is_symlink()
                or not isinstance(reason, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{2,63}", reason)):
            raise SourcePackageError("invalid failed SBOM publication")
        return "failed"
    if (record.get("status") != "validated_structural_and_bounded_coverage"
            or record.get("sbom_artifact") != output.name):
        raise SourcePackageError("SBOM association not validated")
    document = bounded_json(output, MAX_SBOM)
    version, coverage = validate_spdx(document, source_coverage(archive))
    if (record.get("sbom_sha256") != _sha256(output)
            or record.get("syft_version") != version
            or record.get("spdx_version") != document["spdxVersion"]
            or record.get("coverage") != coverage):
        raise SourcePackageError("SBOM publication association mismatch")
    return "validated"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--provenance", required=True, type=Path)
    parser.add_argument("--required", action="store_true")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    try:
        status = (verify_association(args.archive, args.provenance) if args.verify
                  else generate(args.archive, args.provenance, required=args.required))
        if args.required and status != "validated":
            raise SourcePackageError("required SBOM not validated")
        print("Source SBOM: " + status)
    except (SourcePackageError, OSError, ValueError, TypeError, AttributeError) as exc:
        parser.exit(2, "ERROR source SBOM: " + type(exc).__name__ + "\n")


if __name__ == "__main__":
    main()
