"""Bounded external custody intake for retained P4 C3 evidence.

This command is deliberately a custodian, not a repair tool.  It accepts an
explicit, quiesced evidence package, verifies it through the existing retained
receipt verifier, copies only the selected records into a private no-clobber
custody root, and writes a content-addressed manifest.  Missing, substituted,
or conflicting records are rejected before any custody copy is created.

The owner of the custody root must provision it outside the repository.  The
tool records a mechanically distinct client UID when one is supplied, but it
never claims independent administration or operational trust on that basis.
Those claims remain the responsibility of the external administrator and
independent reviewer.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

import dev_storage_c3_retained as retained
import dev_storage_policy as p
from dev_storage_fs import (
    absolute_dir,
    open_member,
    relative_dir,
    rename_noreplace,
    require_private,
    stat_key,
)


MANIFEST_SCHEMA = "p4-c3-custody-manifest"
MARKER_NAME = ".p4-c3-custodian.json"
MAX_FILES = 128
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_BYTES = 256 * 1024 * 1024
RELATIVE_RE = re.compile(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*")


def _now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _outside_repo(path):
    path = Path(path)
    if (not path.is_absolute() or path == Path("/") or ".." in path.parts
            or path == p.ROOT or p.ROOT in path.parents):
        raise p.PolicyError("P4_C3_CUSTODY_PATH_INVALID")
    return path


def _relative(value, suffix=None):
    if (not isinstance(value, str) or len(value) > 512
            or not RELATIVE_RE.fullmatch(value)
            or any(part in {".", ".."} for part in value.split("/"))):
        raise p.PolicyError("P4_C3_CUSTODY_RELATIVE_PATH_INVALID")
    if suffix is not None and not value.endswith(suffix):
        raise p.PolicyError("P4_C3_CUSTODY_RELATIVE_PATH_INVALID")
    return value


def _private_dir(path, *, create=False):
    path = _outside_repo(path)
    if path.is_symlink():
        raise p.PolicyError("P4_C3_CUSTODY_SYMLINK")
    if create and not path.exists():
        with absolute_dir(path.parent) as parent:
            try:
                os.mkdir(path.name, 0o700, dir_fd=parent)
                os.fsync(parent)
            except FileExistsError:
                pass
    if not path.is_dir():
        raise p.PolicyError("P4_C3_CUSTODY_DIRECTORY_REQUIRED")
    with absolute_dir(path) as fd:
        require_private(fd)
    return path


def _read_file(path, limit=MAX_FILE_BYTES, *, private=True):
    path = _outside_repo(path)
    if path.is_symlink() or not path.is_file():
        raise p.PolicyError("P4_C3_CUSTODY_FILE_REQUIRED")
    with absolute_dir(path.parent) as parent:
        with open_member(parent, path.name, private=private) as fd:
            before = os.fstat(fd)
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or before.st_size > limit):
                raise p.PolicyError("P4_C3_CUSTODY_FILE_LIMIT")
            raw = bytearray()
            while len(raw) <= limit:
                chunk = os.read(fd, min(1024 * 1024, limit + 1 - len(raw)))
                if not chunk:
                    break
                raw.extend(chunk)
            after = os.fstat(fd)
            if len(raw) > limit or stat_key(before) != stat_key(after):
                raise p.PolicyError("P4_C3_CUSTODY_SOURCE_CHANGED")
            return bytes(raw)


def _read_json(path, limit=MAX_FILE_BYTES):
    try:
        return p.decode(_read_file(path, limit))
    except p.PolicyError:
        raise
    except (UnicodeError, TypeError, ValueError) as exc:
        raise p.PolicyError("P4_C3_CUSTODY_JSON_INVALID") from exc


def _write_json_noreplace(root, relative, value):
    root = _private_dir(root)
    relative = _relative(relative, ".json")
    parent_name, _, name = relative.rpartition("/")
    if parent_name:
        with absolute_dir(root) as root_fd:
            with relative_dir(root_fd, parent_name, create=True, private=True):
                pass
    # Reopen after directory creation; the context above intentionally does
    # not retain an open descriptor across the write.
    with absolute_dir(root) as root_fd:
        parent_fd = root_fd
        if parent_name:
            with relative_dir(root_fd, parent_name, private=True) as nested:
                return _write_fd_noreplace(nested, name, value, root_fd)
        return _write_fd_noreplace(parent_fd, name, value, root_fd)


def _write_fd_noreplace(parent_fd, name, value, sync_fd):
    payload = p.canonical(value)
    temporary = f".{name}.partial.{os.getpid()}"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    created = False
    try:
        fd = os.open(temporary, flags, 0o600, dir_fd=parent_fd)
        created = True
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(parent_fd)
        rename_noreplace(parent_fd, temporary, parent_fd, name)
        os.fsync(sync_fd)
    except BaseException:
        if created:
            try:
                os.unlink(temporary, dir_fd=parent_fd)
            except OSError:
                pass
        raise


def _load_marker(root):
    root = _private_dir(root)
    marker = _read_json(root / MARKER_NAME, 16 * 1024)
    expected = {"schema_version", "owner_uid", "owner_gid", "client_uid",
                "created_at", "mode", "administrative_independence"}
    if set(marker) != expected or marker["schema_version"] != "pocketlab-lite.p4-c3-custodian/v1":
        raise p.PolicyError("P4_C3_CUSTODY_MARKER_INVALID")
    info = os.stat(root, follow_symlinks=False)
    if (info.st_uid != os.geteuid() or marker["owner_uid"] != os.geteuid()
            or marker["owner_gid"] != os.getegid()
            or marker["client_uid"] == marker["owner_uid"]
            or marker["mode"] != "read-only-c3-intake"
            or marker["administrative_independence"] != "not_attested"):
        raise p.PolicyError("P4_C3_CUSTODY_OWNER_OR_SEPARATION_INVALID")
    return marker


def provision(state_dir, client_uid):
    if not isinstance(client_uid, int) or client_uid < 0 or client_uid == os.geteuid():
        raise p.PolicyError("P4_C3_CUSTODY_CLIENT_UID_INVALID")
    state_dir = _private_dir(state_dir, create=True)
    marker = {
        "schema_version": "pocketlab-lite.p4-c3-custodian/v1",
        "owner_uid": os.geteuid(),
        "owner_gid": os.getegid(),
        "client_uid": client_uid,
        "created_at": _now(),
        "mode": "read-only-c3-intake",
        "administrative_independence": "not_attested",
    }
    _write_json_noreplace(state_dir, MARKER_NAME, marker)
    return {"state_dir": str(state_dir), "marker": marker,
            "independent_administration": "not_attested"}


def _quiescence_record(path, journal):
    record = _read_json(path, 64 * 1024)
    p.validate_schema("p4-c3-journal-quiescence", record)
    expected = {"schema_version", "journal_path", "journal_sha256", "journal_size",
                "writer_quiesced", "observed_at", "observer_uid", "sidecars"}
    if set(record) != expected or record["schema_version"] != "pocketlab-lite.p4-c3-journal-quiescence/v1":
        raise p.PolicyError("P4_C3_JOURNAL_QUIESCENCE_INVALID")
    journal = _outside_repo(journal)
    if (record["journal_path"] != str(journal) or record["writer_quiesced"] is not True
            or record["observer_uid"] != os.geteuid()
            or not re.fullmatch(r"[a-f0-9]{64}", record["journal_sha256"])
            or not isinstance(record["journal_size"], int) or record["journal_size"] < 0
            or not isinstance(record["sidecars"], list) or len(record["sidecars"]) > 2):
        raise p.PolicyError("P4_C3_JOURNAL_QUIESCENCE_INVALID")
    data = _read_file(journal)
    if (len(data) != record["journal_size"]
            or hashlib.sha256(data).hexdigest() != record["journal_sha256"]):
        raise p.PolicyError("P4_C3_JOURNAL_CHANGED_AFTER_QUIESCENCE")
    observed = {}
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(journal) + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            side = _read_file(sidecar)
            observed[suffix] = {"sha256": hashlib.sha256(side).hexdigest(),
                                "size": len(side)}
    expected_sidecars = {item.get("suffix"): item for item in record["sidecars"]}
    if set(expected_sidecars) != set(observed):
        raise p.PolicyError("P4_C3_JOURNAL_SIDECAR_CHANGED")
    for suffix, item in observed.items():
        expected_item = expected_sidecars[suffix]
        if (set(expected_item) != {"suffix", "sha256", "size"}
                or expected_item != {"suffix": suffix, **item}):
            raise p.PolicyError("P4_C3_JOURNAL_SIDECAR_CHANGED")
    return record


def _load_index(path):
    index = _read_json(path, 64 * 1024)
    if not isinstance(index, dict):
        raise p.PolicyError("P4_C3_CUSTODY_INDEX_INVALID")
    for case_id, entry in index.items():
        if (not isinstance(case_id, str) or not re.fullmatch(r"Q[0-9-]+", case_id)
                or not isinstance(entry, dict) or set(entry) != {"path", "public_key"}):
            raise p.PolicyError("P4_C3_CUSTODY_INDEX_INVALID")
        _relative(entry["path"], ".signed.json")
        if not isinstance(entry["public_key"], str) or not re.fullmatch(r"[a-f0-9]{64}", entry["public_key"]):
            raise p.PolicyError("P4_C3_CUSTODY_INDEX_INVALID")
    return index


def _input_paths(evidence_root, index_path, review_root, journal, quiescence):
    evidence_root = _private_dir(evidence_root)
    review_root = _private_dir(review_root)
    index_path = _outside_repo(index_path)
    journal = _outside_repo(journal)
    quiescence = _outside_repo(quiescence)
    _read_file(index_path, 64 * 1024)
    _read_file(journal)
    _read_file(quiescence, 64 * 1024)
    index = _load_index(index_path)
    paths = [("public-key-index", None, index_path, "index.json")]
    for case_id, entry in sorted(index.items()):
        source = evidence_root / entry["path"]
        paths.append(("receipt", case_id, source, "evidence/" + entry["path"]))
        review = review_root / (case_id + ".review.json")
        paths.append(("review", case_id, review, "reviews/" + review.name))
    paths.append(("journal", None, journal, "journal/standard-reservations.sqlite3"))
    for suffix in ("-wal", "-shm"):
        sidecar = Path(str(journal) + suffix)
        if sidecar.exists() or sidecar.is_symlink():
            paths.append(("journal-sidecar", None, sidecar,
                          "journal/standard-reservations.sqlite3" + suffix))
    paths.append(("quiescence", None, quiescence, "journal-quiescence.json"))
    if len(paths) > MAX_FILES:
        raise p.PolicyError("P4_C3_CUSTODY_FILE_COUNT_LIMIT")
    return index, paths


def _copy_file(source, destination):
    source = _outside_repo(source)
    destination = _outside_repo(destination)
    with absolute_dir(source.parent) as source_parent:
        with open_member(source_parent, source.name, private=True) as source_fd:
            before = os.fstat(source_fd)
            if before.st_size > MAX_FILE_BYTES:
                raise p.PolicyError("P4_C3_CUSTODY_FILE_LIMIT")
            with absolute_dir(destination.parent) as destination_parent:
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
                try:
                    destination_fd = os.open(destination.name, flags, 0o600,
                                             dir_fd=destination_parent)
                except FileExistsError as exc:
                    raise p.PolicyError("P4_C3_CUSTODY_DESTINATION_CONFLICT") from exc
                digest = hashlib.sha256()
                total = 0
                try:
                    while True:
                        chunk = os.read(source_fd, 1024 * 1024)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > MAX_FILE_BYTES:
                            raise p.PolicyError("P4_C3_CUSTODY_FILE_LIMIT")
                        digest.update(chunk)
                        view = memoryview(chunk)
                        while view:
                            written = os.write(destination_fd, view)
                            view = view[written:]
                    os.fsync(destination_fd)
                finally:
                    os.close(destination_fd)
                if stat_key(before) != stat_key(os.fstat(source_fd)) or total != before.st_size:
                    raise p.PolicyError("P4_C3_CUSTODY_SOURCE_CHANGED")
                return {"sha256": digest.hexdigest(), "size": total}


def _mkdir_relative(root, relative):
    if relative in ("", "."):
        return
    relative = _relative(relative)
    with absolute_dir(root) as root_fd:
        with relative_dir(root_fd, relative, create=True, private=True):
            pass


def _digest_manifest(manifest):
    body = dict(manifest)
    body.pop("custody_digest", None)
    return p.digest(body)


def _binding_summaries(evidence_root, index):
    result = []
    for case_id, entry in sorted(index.items()):
        receipt = _read_json(evidence_root / entry["path"], 64 * 1024)
        body = receipt["body"]
        reservation = body.get("managed_reservation", {})
        result.append({
            "case_id": case_id,
            "receipt_digest": p.digest(receipt),
            "qualification_run_id": body["qualification_run_id"],
            "workspace": body["binding"]["workspace"],
            "source_head": body["source_head"],
            "source_tree": body["source_tree"],
            "reservation_id": reservation.get("reservation_id"),
        })
    return result


def _manifest(marker, copied, bindings, verification):
    files = []
    for item in copied:
        entry = {"role": item["role"], "path": item["destination"],
                 "sha256": item["sha256"], "size": item["size"]}
        if item["case_id"] is not None:
            entry["case_id"] = item["case_id"]
        files.append(entry)
    files.sort(key=lambda item: item["path"])
    base = {
        "schema_version": "pocketlab-lite.p4-c3-custody-manifest/v1",
        "custody_id": p.digest({"files": files, "bindings": bindings}),
        "created_at": _now(),
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "source": {"closure_head": retained.CLOSURE_HEAD,
                    "closure_tree": retained.CLOSURE_TREE,
                    "source_head": retained.SOURCE_HEAD,
                    "source_tree": retained.SOURCE_TREE},
        "case_ids": sorted(item["case_id"] for item in bindings),
        "files": files,
        "bindings": bindings,
        "owner": {"owner_uid": marker["owner_uid"],
                  "owner_gid": marker["owner_gid"],
                  "client_uid": marker["client_uid"],
                  "mechanical_uid_separation": marker["owner_uid"] != marker["client_uid"],
                  "administrative_independence": "not_attested"},
        "verification": {"verified_receipts": verification["verified_receipts"],
                          "review_records_verified": verification["review_records_verified"],
                          "journal_verified": verification["journal_verified"]},
    }
    base["custody_digest"] = _digest_manifest(base)
    p.validate_schema(MANIFEST_SCHEMA, base)
    return base


def _verify_manifest(root):
    root = _private_dir(root)
    marker = _load_marker(root)
    manifest = _read_json(root / "custody-manifest.json", 512 * 1024)
    p.validate_schema(MANIFEST_SCHEMA, manifest)
    if _digest_manifest(manifest) != manifest["custody_digest"]:
        raise p.PolicyError("P4_C3_CUSTODY_MANIFEST_CHANGED")
    if manifest["owner"] != {
            "owner_uid": marker["owner_uid"], "owner_gid": marker["owner_gid"],
            "client_uid": marker["client_uid"],
            "mechanical_uid_separation": marker["owner_uid"] != marker["client_uid"],
            "administrative_independence": "not_attested"}:
        raise p.PolicyError("P4_C3_CUSTODY_OWNER_CHANGED")
    listed = {}
    total = 0
    for item in manifest["files"]:
        relative = _relative(item["path"])
        if relative in listed or not relative.startswith("sealed/"):
            raise p.PolicyError("P4_C3_CUSTODY_MANIFEST_INVALID")
        path = root / relative
        details = _read_file(path)
        actual = {"sha256": hashlib.sha256(details).hexdigest(), "size": len(details)}
        if actual != {"sha256": item["sha256"], "size": item["size"]}:
            raise p.PolicyError("P4_C3_CUSTODY_FILE_CHANGED")
        listed[relative] = item
        total += len(details)
    if len(listed) > MAX_FILES or total > MAX_TOTAL_BYTES:
        raise p.PolicyError("P4_C3_CUSTODY_PACKAGE_LIMIT")
    package = root / "sealed"
    result = retained.verify_retained(
        p.ROOT, package / "evidence", package / "index.json",
        review_root=package / "reviews",
        journal_snapshots=[package / "journal/standard-reservations.sqlite3"])
    if not result.get("review_records_verified") or not result.get("journal_verified"):
        raise p.PolicyError("P4_C3_CUSTODY_VERIFICATION_INCOMPLETE")
    if manifest["verification"] != {
            "verified_receipts": len(result["verified_receipts"]),
            "review_records_verified": True, "journal_verified": True}:
        raise p.PolicyError("P4_C3_CUSTODY_VERIFICATION_CHANGED")
    return {"custody_manifest_verified": True,
            "custody_digest": manifest["custody_digest"],
            "custody_id": manifest["custody_id"],
            "owner_uid": marker["owner_uid"], "client_uid": marker["client_uid"],
            "administrative_independence": "not_attested",
            **result}


def seal(args):
    custody_root = _private_dir(args.custody_root)
    marker = _load_marker(custody_root)
    if any(Path(value).resolve() == custody_root for value in
           (args.evidence_root, args.review_root, args.index, args.journal_snapshot,
            args.quiescence_record)):
        raise p.PolicyError("P4_C3_CUSTODY_SOURCE_OVERLAP")
    _quiescence_record(args.quiescence_record, args.journal_snapshot)
    index, inputs = _input_paths(args.evidence_root, args.index, args.review_root,
                                 args.journal_snapshot, args.quiescence_record)
    verification = retained.verify_retained(
        p.ROOT, args.evidence_root, args.index,
        review_root=args.review_root, journal_snapshots=[args.journal_snapshot])
    if not verification.get("review_records_verified") or not verification.get("journal_verified"):
        raise p.PolicyError("P4_C3_CUSTODY_SOURCE_INCOMPLETE")
    bindings = _binding_summaries(args.evidence_root, index)
    staging = custody_root / f".sealed.partial.{os.getpid()}"
    _private_dir(staging, create=True)
    copied = []
    total = 0
    try:
        for role, case_id, source, destination in inputs:
            destination_path = staging / destination
            _mkdir_relative(staging, str(destination_path.parent.relative_to(staging)))
            details = _copy_file(source, destination_path)
            total += details["size"]
            if total > MAX_TOTAL_BYTES:
                raise p.PolicyError("P4_C3_CUSTODY_PACKAGE_LIMIT")
            copied.append({"role": role, "case_id": case_id,
                           "destination": "sealed/" + destination,
                           **details})
        # Validate the staged package before exposing it as the custody root.
        # The staging directory itself is verifier-compatible; after the
        # no-clobber rename it becomes custody-root/sealed.
        staged_package = staging
        staged_result = retained.verify_retained(
            p.ROOT, staged_package / "evidence", staged_package / "index.json",
            review_root=staged_package / "reviews",
            journal_snapshots=[staged_package / "journal/standard-reservations.sqlite3"])
        if not staged_result.get("review_records_verified") or not staged_result.get("journal_verified"):
            raise p.PolicyError("P4_C3_CUSTODY_STAGED_VERIFICATION_FAILED")
        # The staging directory already has the verifier-compatible package
        # layout. Expose it as exactly custody-root/sealed, never as a nested
        # or caller-selected alternate path.
        manifest = _manifest(marker, copied, bindings, staged_result)
        with absolute_dir(custody_root) as parent:
            rename_noreplace(parent, staging.name, parent, "sealed")
        _write_json_noreplace(custody_root, "custody-manifest.json", manifest)
        public_result = _verify_manifest(custody_root)
        return {"custody_manifest_created": True,
                "custody_digest": manifest["custody_digest"],
                "verified_receipts": len(public_result["verified_receipts"]),
                "review_records_verified": True, "journal_verified": True,
                "administrative_independence": "not_attested"}
    except BaseException:
        # Leave incomplete staging roots for the custodian to inspect; no
        # verifier will accept them without a complete manifest.
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    provision_parser = sub.add_parser("provision")
    provision_parser.add_argument("--state-dir", required=True, type=Path)
    provision_parser.add_argument("--client-uid", required=True, type=int)
    seal_parser = sub.add_parser("seal")
    seal_parser.add_argument("--custody-root", required=True, type=Path)
    seal_parser.add_argument("--evidence-root", required=True, type=Path)
    seal_parser.add_argument("--index", required=True, type=Path)
    seal_parser.add_argument("--review-root", required=True, type=Path)
    seal_parser.add_argument("--journal-snapshot", required=True, type=Path)
    seal_parser.add_argument("--quiescence-record", required=True, type=Path)
    verify_parser = sub.add_parser("verify")
    verify_parser.add_argument("--custody-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "provision":
            result = provision(args.state_dir, args.client_uid)
        elif args.command == "seal":
            result = seal(args)
        else:
            result = _verify_manifest(args.custody_root)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, p.PolicyError, KeyError, TypeError, ValueError):
        print("P4_C3_CUSTODY_BLOCKED", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
