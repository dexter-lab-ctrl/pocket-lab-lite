#!/usr/bin/env python3
"""Bounded P2 producer projections. Metadata is untrusted; no path from it is opened.

Only explicitly selected repository-local metadata is read. No recursive inventory,
DB opens, process signals, NAS access, producer callbacks or writes.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import stat

import dev_storage_observation as observation
from dev_storage_policy import (
    PolicyError, SIGNAL_REASONS, decode, digest, instant, safe_path, utc, validate_schema,
)

DOCS = ".pocketlab-dev/validation/docs-scratch"
SCRATCH = ".pocketlab-dev/tmp/playwright"
QUAL = ".pocketlab-dev/qualification-runs"
RELEASES = ".pocketlab-dev/releases"
MAX_SELECTED = 32
MAX_MOUNTINFO = 1024 * 1024
LOCAL_FS = {"ext2", "ext3", "ext4", "xfs", "btrfs", "f2fs", "tmpfs", "overlay",
            "zfs", "ntfs", "ntfs3", "vfat", "exfat", "apfs", "ufs", "drvfs"}


def mounts():
    """Linux/WSL mount inventory only; unavailable or unrecognized => protected."""
    try:
        with open("/proc/self/mountinfo", "rb") as handle:
            raw = handle.read(MAX_MOUNTINFO + 1)
        if len(raw) > MAX_MOUNTINFO:
            raise PolicyError("MOUNT_OBSERVATION_LIMIT")
        rows = []
        for line in raw.decode().splitlines():
            left, right = line.split(" - ", 1)
            mountpoint = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), left.split()[4])
            rows.append((Path(mountpoint), right.split()[0]))
        if not rows:
            raise PolicyError("MOUNT_OBSERVATION_UNAVAILABLE")
        return rows
    except (OSError, ValueError, UnicodeError, IndexError) as exc:
        raise PolicyError("MOUNT_OBSERVATION_UNAVAILABLE") from exc


class LocalObservation:
    """Open only exact relative paths under a known local root using no-follow fds."""
    def __init__(self, root):
        self.root = Path(root).absolute()
        self.mounts = mounts()
        applicable = [(path, fs) for path, fs in self.mounts
                      if self.root == path or self.root.is_relative_to(path)]
        if not applicable or max(applicable, key=lambda pair: len(pair[0].parts))[1] not in LOCAL_FS:
            raise PolicyError("LOCAL_FILESYSTEM_UNPROVEN")
        if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
            raise PolicyError("NOFOLLOW_UNAVAILABLE")
        for part in (self.root, *self.root.parents):
            if part.is_symlink():
                raise PolicyError("ROOT_SYMLINK")
        if not self.root.is_dir():
            raise PolicyError("ROOT_UNAVAILABLE")

    def _fence(self, relative):
        if not safe_path(relative):
            raise PolicyError("PATH_INVALID")
        target = self.root / relative
        if any(path != self.root and path.is_relative_to(self.root)
               and (path == target or target.is_relative_to(path)) for path, _ in self.mounts):
            raise PolicyError("MOUNT_BOUNDARY")

    def _open(self, relative, *, metadata):
        self._fence(relative)
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(self.root, flags | os.O_DIRECTORY)
        try:
            device = os.fstat(fd).st_dev
            parts = relative.split("/")
            for i, part in enumerate(parts):
                last = i == len(parts) - 1
                # Stat before opening so FIFOs, devices and sockets are never opened.
                observation.tick()
                try:
                    info = os.stat(part, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError:
                    observation.missing(fd)
                    raise
                if info.st_dev != device or stat.S_ISLNK(info.st_mode):
                    raise PolicyError("UNSAFE_FILESYSTEM_MEMBER")
                if last and not metadata:
                    if not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                        raise PolicyError("SPECIAL_FILESYSTEM_MEMBER")
                    if observation.active():
                        from dev_storage_fs import open_member
                        with open_member(fd, part, directory=stat.S_ISDIR(info.st_mode), metadata_only=True):
                            pass
                    return info
                if last and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
                    raise PolicyError("UNSAFE_METADATA_MEMBER")
                if not last and not stat.S_ISDIR(info.st_mode):
                    raise PolicyError("NON_DIRECTORY_ANCESTOR")
                new = os.open(part, flags | (os.O_DIRECTORY if not last else getattr(os, "O_NONBLOCK", 0)), dir_fd=fd)
                current = os.fstat(new)
                if (current.st_dev, current.st_ino, stat.S_IFMT(current.st_mode)) != (info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode)):
                    os.close(new)
                    raise PolicyError("OBSERVATION_RACE")
                os.close(fd)
                fd = new
            observation.remember(fd)
            result = fd
            fd = None
            return result
        finally:
            if fd is not None:
                os.close(fd)

    def read(self, relative, limit):
        fd = self._open(relative, metadata=True)
        with os.fdopen(fd, "rb") as handle:
            before = os.fstat(handle.fileno())
            data = handle.read(limit + 1)
            after = os.fstat(handle.fileno())
            observation.remember(handle.fileno())
        if not data or len(data) > limit:
            raise PolicyError("METADATA_SIZE_LIMIT")
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise PolicyError("METADATA_CHANGED")
        payload = decode(data)
        if not isinstance(payload, dict):
            raise PolicyError("METADATA_NOT_OBJECT")
        return payload, hashlib.sha256(data).hexdigest()

    def existence(self, relative):
        try:
            descriptor = self._open(relative, metadata=False)
            if isinstance(descriptor, int):
                os.close(descriptor)
            return "present", "uncertain"  # descendants/mounts not recursively inspected
        except FileNotFoundError:
            return "absent", "verified"
        except (OSError, PolicyError):
            return "unknown", "uncertain"


def opaque(value, fallback="unknown"):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,159}", value) else fallback


def date(value):
    try:
        return utc(value)
    except (PolicyError, TypeError, ValueError):
        return None


def facts_row(producer, run, location, kind, at, *, schema=None, source=None,
              state="unknown", outcome="unknown", original="unknown", existence="unknown",
              ownership="unknown", containment="uncertain", sensitivity="unknown",
              anchor=None, evidence=(), signals=None, record_type="exact"):
    # Missing inputs are deliberately unknown. Explicit normalized inputs are
    # necessary for proof of full reference coverage or regeneration eligibility.
    return {
        "producer_id": producer, "producer_run_id": opaque(run), "logical_path": location,
        "artifact_type": kind, "source_identity": opaque(source, None), "manifest_schema": schema,
        "record_type": record_type, "producer_state": "known" if producer != "unknown" else "unknown",
        "producer_outcome": outcome, "lifecycle_state": state, "original_state": opaque(original),
        "existence": existence, "ownership": ownership, "sensitivity": sensitivity,
        "containment": containment, "observed_at": utc(at), "retention_anchor": date(anchor),
        "signals": {**dict.fromkeys(SIGNAL_REASONS, None), **(signals or {})},
        "evidence_refs": sorted(set(evidence)), "reference_complete": False,
        "regeneration_verified": False, "storage_tier": "protected_local",
        "measurement": {"artifact_count": 1 if record_type == "exact" else 0, "run_count": 1,
                        "apparent_bytes": None, "allocated_bytes": None, "measured_scope": "unknown",
                        "measurement_status": "not_applicable" if existence == "absent" else "unmeasured",
                        "observed_at": utc(at), "allocation_identity": None, "disjoint": False,
                        "reason": "NO_RECURSIVE_MEASUREMENT"},
    }


def unknown(relative, at, reason):
    # Do not emit an arbitrary raw path or the manifest's content.
    return facts_row("unknown", digest(relative)[:24], "unknown/" + digest(relative)[:32],
                     "unknown", at, evidence=(), signals={"metadata_incomplete": True,
                     "manifest_missing": reason == "missing", "filesystem_uncertain": True})


def docs_rows(obs, relative, at):
    run = Path(relative).stem
    manifest, mh = obs.read(relative, 64 * 1024)
    if (manifest.get("schema_version") != 2 or manifest.get("producer") != "pocketlab-lite.docs-playwright"
            or manifest.get("run_id") != run or not re.fullmatch(r"[0-9a-f]{32}", run)):
        raise PolicyError("DOCS_MANIFEST_UNSUPPORTED")
    repo = manifest.get("repository") or {}
    cleanup = manifest.get("cleanup") or {}
    source = repo.get("head_sha")
    identity = (repo.get("repository") == "dexter-lab-ctrl/pocket-lab-lite"
                and repo.get("repository_root") == str(obs.root)
                and isinstance(source, str) and re.fullmatch(r"[0-9a-f]{40,64}", source))
    outcome_data = manifest.get("test_outcome") or {}
    original = manifest.get("lifecycle_state")
    states = {"running": "running", "completed": "completed", "failed": "failed",
              "interrupted": "interrupted", "protected": "owner_review_required",
              "completed-cleanup-blocked": "owner_review_required"}
    outcome = {"success": "success", "failed": "failure", "startup-failure": "failure",
               "interrupted": "interrupted"}.get(outcome_data.get("status"), "unknown")
    state = states.get(original, "unknown")
    receipt_rel = f"{DOCS}/receipts/{run}.json"
    receipt = None
    refs = [mh]
    try:
        receipt, rh = obs.read(receipt_rel, 16 * 1024)
        refs.append(rh)
    except (OSError, PolicyError):
        pass
    matching = bool(receipt and receipt.get("schema_version") == 2
                    and receipt.get("producer") == manifest["producer"] and receipt.get("run_id") == run
                    and receipt.get("lifecycle_state") == original
                    and receipt.get("test_outcome") == outcome_data
                    and receipt.get("completed_at") == manifest.get("completed_at")
                    and (receipt.get("cleanup") or {}).get("status") == cleanup.get("status")
                    and (receipt.get("cleanup") or {}).get("removed_owned_scratch") is cleanup.get("removed_owned_scratch")
                    and cleanup.get("receipt_path") == f"receipts/{run}.json")
    scratch_rel = f"{SCRATCH}/docs-{run[:6]}"
    path_matches = (manifest.get("owned_scratch_name") == f"docs-{run[:6]}"
                    and manifest.get("scratch_root") == str(obs.root / ".pocketlab-dev/tmp")
                    and manifest.get("owned_scratch_path") == str(obs.root / scratch_rel))
    scratch_exists, containment = obs.existence(scratch_rel) if path_matches else ("unknown", "uncertain")
    removed = (matching and original == "completed" and outcome == "success"
               and type(outcome_data.get("exit_code")) is int and outcome_data["exit_code"] == 0
               and cleanup.get("status") == "removed-owned-disposable-scratch"
               and cleanup.get("removed_owned_scratch") is True)
    leases = manifest.get("active_leases")
    processes = manifest.get("owned_subprocesses")
    signals = {"active_lease": bool(leases) if isinstance(leases, list) else None,
               "process_identity_uncertain": True if not removed else False,
               "active_process_group": None if processes else False if isinstance(processes, list) else None,
               "shutdown_unresolved": not removed,
               "cleanup_unresolved": not removed,
               "receipt_missing": not matching,
               "conflicting_evidence": bool(removed and scratch_exists != "absent"),
               "manifest_missing": False, "filesystem_uncertain": containment != "verified"}
    if removed and scratch_exists != "absent":
        state = "owner_review_required"
    common = dict(schema="2", source=source, state=state, outcome=outcome,
                  original=original, ownership="partial" if identity else "unresolved",
                  anchor=manifest.get("completed_at"), evidence=refs)
    rows = [facts_row(manifest["producer"], run, scratch_rel,
                      "successful_managed_scratch" if removed else "interrupted" if outcome == "interrupted" else "failed_diagnostics",
                      at, existence=scratch_exists, containment=containment,
                      sensitivity="potentially_sensitive", signals=signals, **common)]
    for logical, category in ((relative, "lifecycle_metadata"), (receipt_rel, "lifecycle_metadata"),
                              (f"{DOCS}/runs/{run}", "failed_diagnostics" if outcome != "success" else "routine_report")):
        present, safe = obs.existence(logical)
        # Producer's successful scratch cleanup never disposes evidence.
        rows.append(facts_row(manifest["producer"], run, logical, category, at,
                              existence=present, containment=safe, sensitivity="potentially_sensitive",
                              signals={**signals, "audit_hold": True}, **common))
    return rows


def qualification_rows(obs, relative, at):
    manifest, mh = obs.read(relative, 256 * 1024)
    run = opaque(manifest.get("run_id"))
    root_rel = str(Path(relative).parent)
    if manifest.get("schema") != "pocketlab.coordinated-runtime-qualification/v2":
        raise PolicyError("QUALIFICATION_MANIFEST_UNSUPPORTED")
    refs = [mh]
    if "p4_storage_owner_digest" in manifest:
        from dev_storage_protected import ROOT_OWNER, ROOT_VERSION, root_identity
        owner, oh = obs.read(root_rel + "/" + ROOT_OWNER, 16 * 1024)
        info = obs._open(root_rel, metadata=False)
        if (owner.get("schema_version") != ROOT_VERSION or owner.get("producer_id") != "qualification-controller"
                or owner.get("run_id") != run or owner.get("source_commit") != manifest.get("candidate_sha")
                or owner.get("root_identity") != root_identity(info)
                or owner.get("execution_authorization") is not False or owner.get("reference_complete") is not False
                or digest(owner) != manifest["p4_storage_owner_digest"]):
            raise PolicyError("P4_CONTROLLER_ROOT_CONFLICT")
        refs.append(oh)
    elif root_rel.split("/")[-1] != run:
        # Controller can allocate a directory name distinct from its process run ID.
        # Without a new root marker this is a protected unresolved observation.
        pass
    phase, status = manifest.get("phase"), manifest.get("status")
    cleanup = manifest.get("cleanup") or {}
    exists, contain = obs.existence(root_rel)
    outcome = {"PASS": "success", "FAIL": "failure", "BLOCKED": "blocked"}.get(status, "unknown")
    if phase == "cleaned":
        state = "completed" if outcome == "success" and cleanup.get("root_removed") is True and exists == "absent" else "owner_review_required"
    else:
        state = {"prepared": "prepared", "awaiting_owner": "owner_review_required",
                 "owner_ready": "resumable", "candidate_owner_ready": "resumable",
                 "recovery_required": "recovery_required", "committed": "recovery_required",
                 "recovered": "owner_review_required"}.get(phase, "unknown")
    expiry = date(manifest.get("expires_at"))
    identity = manifest.get("run_root") == str(obs.root / root_rel) and (len(refs) == 2 or root_rel.split("/")[-1] == run)
    signals = {"active_lease": instant(expiry) > instant(at) if expiry else None,
               "active_process": None,
               "process_identity_uncertain": True,
               "cleanup_unresolved": cleanup.get("status") != "PASS" or cleanup.get("root_removed") is not True,
               "shutdown_unresolved": cleanup.get("run_owned_services_stopped") is not True,
               "checkpoint_present": manifest.get("next_action") not in {"none", None},
               "recovery_dependency": bool(manifest.get("package")) or state in {"resumable", "recovery_required"},
               "manifest_missing": False,
               "conflicting_evidence": bool(cleanup.get("root_removed") is True and exists != "absent")}
    return [facts_row("qualification-controller", run, root_rel, "qualification_environment", at,
                      schema=manifest["schema"], source=manifest.get("candidate_sha"),
                      original=phase, state=state, outcome=outcome, existence=exists,
                      ownership="partial" if identity else "unresolved", containment=contain,
                      sensitivity="restricted", anchor=manifest.get("updated_at"), evidence=refs, signals=signals)]


def coordinated_rows(obs, relative, at):
    report, rh = obs.read(relative, 256 * 1024)
    if report.get("schema_version") != 1 or report.get("qualification") != "isolated-dev-pc-coordinated-runtime-preflight":
        raise PolicyError("PREFLIGHT_SCHEMA_UNSUPPORTED")
    run = opaque(report.get("run_id"))
    cleanup = report.get("cleanup") or {}
    outcome = {"PASS": "success", "FAIL": "failure", "BLOCKED": "blocked"}.get(report.get("status"), "unknown")
    # The runner does not persist an authoritative exact root path. A retained
    # root is not inferred from a name; an aggregate is never an exact target.
    removed = cleanup.get("root_removed") is True
    return [facts_row("coordinated-runtime", run, f"scratch/coordinated-runtime/{run}", "qualification_environment", at,
                      schema="1", source=report.get("candidate_sha"), original=report.get("status"),
                      state="owner_review_required", outcome=outcome, existence="absent" if removed else "unknown",
                      sensitivity="restricted", ownership="partial", anchor=report.get("started_at"),
                      evidence=[rh], signals={"cleanup_unresolved": not removed,
                      "shutdown_unresolved": cleanup.get("run_owned_services_stopped") is not True,
                      "recovery_dependency": True, "operator_pin": report.get("p4_keep_root") if type(report.get("p4_keep_root")) is bool else None}, record_type="aggregate")]


def coordinated_run_rows(obs, relative, at):
    owner, oh = obs.read(relative, 16 * 1024)
    validate_schema("p4-coordinated-run", owner)
    if owner["record_type"] != "owner" or Path(relative).parent.name != owner["run_id"]:
        raise PolicyError("P4_RUNTIME_RUN_PROVENANCE_CHANGED")
    run = owner["run_id"]
    root = str(Path(relative).parent)
    terminal_path = root + "/terminal.json"
    terminal = None
    evidence = [oh]
    try:
        terminal, th = obs.read(terminal_path, 16 * 1024)
        validate_schema("p4-coordinated-run", terminal)
        if (terminal["record_type"] != "terminal" or terminal["run_id"] != run
                or terminal["owner_digest"] != digest(owner)
                or terminal["source_commit"] != owner["source_commit"]
                or terminal["keep_root"] != owner["keep_root"]
                or instant(terminal["completed_at"]) < instant(owner["created_at"])):
            raise PolicyError("P4_RUNTIME_TERMINAL_CONFLICT")
        evidence.append(th)
    except FileNotFoundError:
        pass
    # No current root existence inference from historical report cleanup.
    signals = {"reference_incomplete": True, "recovery_dependency": True,
               "operator_pin": owner["keep_root"], "receipt_missing": terminal is None,
               "shutdown_unresolved": not terminal or not terminal["services_stopped"],
               "cleanup_unresolved": not terminal or terminal["cleanup_status"] != "PASS",
               "process_identity_uncertain": True}
    state = "owner_review_required"
    outcome = ({"PASS": "success", "FAIL": "failure", "BLOCKED": "blocked"}.get(terminal["outcome"], "unknown")
               if terminal else "unknown")
    rows = [facts_row("coordinated-runtime", run, root, "qualification_environment", at,
              schema=owner["schema_version"], source=owner["source_commit"],
              original="terminal-recorded" if terminal else "owner-only", state=state, outcome=outcome,
              existence="unknown", ownership="partial", sensitivity="restricted",
              anchor=owner["created_at"], evidence=evidence, signals=signals, record_type="aggregate")]
    for path in [relative] + ([terminal_path] if terminal else []):
        present, containment = obs.existence(path)
        rows.append(facts_row("coordinated-runtime", run, path, "lifecycle_metadata", at,
              schema=owner["schema_version"], source=owner["source_commit"],
              state=state, outcome=outcome, existence=present, ownership="partial",
              containment=containment, sensitivity="restricted", anchor=owner["created_at"],
              evidence=evidence, signals={**signals, "audit_hold": True}))
    return rows


def release_rows(obs, relative, at):
    source, sh = obs.read(relative, 256 * 1024)
    if (source.get("schema_version") != "pocketlab-lite.source-archive/v1"
            or source.get("repository") != "dexter-lab-ctrl/pocket-lab-lite"):
        raise PolicyError("RELEASE_PROVENANCE_UNSUPPORTED")
    artifact = source.get("artifact")
    if not safe_path(artifact) or "/" in artifact or not artifact.endswith(".tar.gz"):
        raise PolicyError("RELEASE_ARTIFACT_ID_INVALID")
    location = str(Path(relative).parent / artifact)
    exists, contain = obs.existence(location)
    refs = [sh]
    sbom_missing, conflict = True, False
    try:
        sbom, bh = obs.read(str(Path(relative).parent / "sbom-association.json"), 256 * 1024)
        refs.append(bh)
        sbom_missing = False
        conflict = (sbom.get("schema_version") != "pocketlab-lite.source-sbom-association/v1"
                    or sbom.get("source_archive") != artifact
                    or sbom.get("source_sha256") != source.get("archive_sha256")
                    or sbom.get("source_commit") != source.get("source_commit")
                    or sbom.get("source_tree") != source.get("source_tree"))
    except (OSError, PolicyError):
        pass
    return [facts_row("source-packaging", opaque(source.get("archive_sha256")), location, "historical_archive", at,
                      schema=source["schema_version"], source=source.get("source_commit"),
                      state="owner_review_required", original="provenance-present", outcome="unknown",
                      existence=exists, ownership="partial", containment=contain,
                      sensitivity="potentially_sensitive", anchor=source.get("created_at"),
                      evidence=refs, signals={"historical_exposure_hold": True, "release_reference": True,
                      "receipt_missing": sbom_missing, "conflicting_evidence": conflict})]


def developer_package_rows(obs, relative, at):
    owner, oh = obs.read(relative, 16 * 1024)
    validate_schema("p4-developer-package", owner)
    root = str(Path(relative).parent)
    run = Path(relative).parent.name
    if owner["record_type"] != "owner" or owner["run_id"] != run:
        raise PolicyError("P4_PACKAGE_PROVENANCE_CHANGED")
    terminal = None
    refs = [oh]
    try:
        terminal, th = obs.read(root + "/terminal.json", 16 * 1024)
        validate_schema("p4-developer-package", terminal)
        if (terminal["record_type"] != "terminal" or terminal["run_id"] != run
                or terminal["owner_digest"] != digest(owner)
                or instant(terminal["completed_at"]) < instant(owner["created_at"])):
            raise PolicyError("P4_PACKAGE_TERMINAL_CONFLICT")
        refs.append(th)
    except FileNotFoundError:
        pass
    # Package bytes are never opened by inventory. Matching metadata digests
    # still do not establish current payload integrity or promotion closure.
    conflict = False
    if terminal and terminal["outcome"] == "completed":
        source, ph = obs.read(root + "/pocketlab-source-provenance.json", 256 * 1024)
        sbom, sh = obs.read(root + "/sbom-association.json", 256 * 1024)
        refs.extend([ph, sh])
        conflict = (digest(source) != terminal["provenance_digest"]
                    or digest(sbom) != terminal["association_digest"]
                    or source.get("archive_sha256") != terminal["archive_digest"]
                    or source.get("source_commit") != owner["source_commit"]
                    or source.get("source_tree") != owner["source_tree"]
                    or (source.get("selection") or {}).get("selection_sha256") != terminal["selection_digest"]
                    or sbom.get("source_sha256") != terminal["archive_digest"]
                    or terminal["sbom_association"] != "validated")
    outcome = "success" if terminal and terminal["outcome"] == "completed" and not conflict else "unknown"
    paths = [(root + "/developer-source.tar.gz", "historical_archive"), (relative, "lifecycle_metadata")]
    if terminal:
        paths.append((root + "/terminal.json", "lifecycle_metadata"))
    rows = []
    for path, kind in paths:
        present, containment = obs.existence(path)
        rows.append(facts_row("source-packaging", run, path, kind, at,
            schema=owner["schema_version"], source=owner["source_commit"],
            state="owner_review_required", outcome=outcome, original=terminal["outcome"] if terminal else "owner-only",
            existence=present, ownership="partial", containment=containment,
            sensitivity="potentially_sensitive" if kind == "historical_archive" else "restricted",
            anchor=owner["created_at"], evidence=refs,
            signals={"reference_incomplete": True, "receipt_missing": terminal is None,
                     "conflicting_evidence": conflict, "audit_hold": kind == "lifecycle_metadata",
                     "historical_exposure_hold": True}))
    return rows


def browser_rows(obs, relative, at):
    """Only a new managed browser owner/terminal pair; never adopts shared outputs."""
    owner, oh = obs.read(relative, 16 * 1024)
    validate_schema("p4-browser-run", owner)
    run = Path(relative).parent.name
    if owner["record_type"] != "owner" or owner["run_id"] != run:
        raise PolicyError("P4_BROWSER_OWNERSHIP_INVALID")
    root_rel = str(Path(relative).parent)
    terminal_rel = root_rel + "/terminal.json"
    terminal, refs = None, [oh]
    try:
        terminal, th = obs.read(terminal_rel, 16 * 1024)
        validate_schema("p4-browser-run", terminal)
        if (terminal["record_type"] != "terminal" or terminal["run_id"] != run
                or terminal["owner_digest"] != digest(owner)
                or instant(terminal["completed_at"]) < instant(owner["created_at"])):
            raise PolicyError("P4_BROWSER_TERMINAL_MISMATCH")
        outcome, code = terminal["outcome"], terminal["exit_code"]
        if ((outcome == "success" and code != 0)
                or (outcome == "failed" and (code is None or code == 0))
                or (outcome == "interrupted" and code is not None)):
            raise PolicyError("P4_BROWSER_TERMINAL_MISMATCH")
        refs.append(th)
    except FileNotFoundError:
        pass
    outcome = terminal["outcome"] if terminal else "unknown"
    state = {"success": "completed", "failed": "failed", "interrupted": "interrupted"}.get(outcome, "running")
    signals = {"active_lease": None, "process_identity_uncertain": True,
               "reference_incomplete": True, "audit_hold": True,
               "receipt_missing": terminal is None}
    common = dict(schema=owner["schema_version"], source=owner["source_commit"],
                  state=state, outcome={"failed": "failure"}.get(outcome, outcome),
                  original=state, ownership="partial",
                  sensitivity="potentially_sensitive", evidence=refs,
                  anchor=terminal["completed_at"] if terminal else None, signals=signals)
    rows = []
    for logical, kind in ((relative, "lifecycle_metadata"),
                          (terminal_rel, "lifecycle_metadata"),
                          (root_rel + "/reports", "routine_report" if outcome == "success" else "failed_diagnostics"),
                          (root_rel + "/tmp", "unmanaged")):
        present, containment = obs.existence(logical)
        rows.append(facts_row("browser-tests", run, logical, kind, at,
                              existence=present, containment=containment, **common))
    return rows


def summary_rows(obs, relative, at):
    owner, oh = obs.read(relative, 16 * 1024)
    validate_schema("p4-summary-owner", owner)
    producer = owner["producer_id"]
    root_rel = str(Path(relative).parent)
    expected = (DOCS + "/p4-summaries/" if producer == "pocketlab-lite.docs-playwright"
                else ".pocketlab-dev/browser-summaries/") + owner["run_id"]
    if root_rel != expected:
        raise PolicyError("P4_SUMMARY_OWNER_MISMATCH")
    signals = {"reference_incomplete": True, "process_identity_uncertain": True}
    rows = []
    for logical, kind in ((root_rel + "/summary.json", "regenerable_scratch"),
                          (relative, "lifecycle_metadata")):
        present, containment = obs.existence(logical)
        rows.append(facts_row(producer, owner["run_id"], logical, kind, at,
            schema=owner["schema_version"], source=owner["source_digest"],
            state="completed", outcome="success", original="completed",
            existence=present, containment=containment, ownership="partial",
            sensitivity="routine" if kind == "regenerable_scratch" else "potentially_sensitive",
            anchor=owner["completed_at"], evidence=[oh],
            signals={**signals, "audit_hold": kind == "lifecycle_metadata"}))
    return rows


def component_rows(obs, relative, at):
    from dev_storage_profiles import COMPONENTS
    owner, oh = obs.read(relative, 16 * 1024)
    validate_schema("p4-component-owner", owner)
    producer = owner["producer_id"]
    base = COMPONENTS[producer][1] + "/" + owner["run_id"]
    if relative != base + "/owner.json":
        raise PolicyError("P4_COMPONENT_OWNER_MISMATCH")
    rows = []
    for logical, kind in ((base + "/summary.json", "regenerable_scratch"), (relative, "lifecycle_metadata")):
        present, containment = obs.existence(logical)
        rows.append(facts_row(producer, owner["run_id"], logical, kind, at,
            schema=owner["schema_version"], source=owner["source_digest"],
            state="completed", outcome="success", original="completed", existence=present,
            containment=containment, ownership="partial",
            sensitivity="routine" if kind == "regenerable_scratch" else "restricted",
            anchor=owner["completed_at"], evidence=[oh],
            signals={"reference_incomplete": True, "process_identity_uncertain": True,
                     "audit_hold": kind == "lifecycle_metadata"}))
    return rows


def report_rows(obs, relative, at):
    owner, oh = obs.read(relative, 256 * 1024)
    validate_schema("p4-report-owner", owner)
    producer = owner["producer_id"]
    root_rel = str(Path(relative).parent)
    expected = (DOCS + "/p4-report-trees/" if producer == "pocketlab-lite.docs-playwright"
                else ".pocketlab-dev/browser-report-trees/") + owner["run_id"]
    if root_rel != expected:
        raise PolicyError("P4_REPORT_OWNER_MISMATCH")
    signals = {"reference_incomplete": True, "process_identity_uncertain": True}
    rows = []
    for logical, kind in ((root_rel + "/report", "regenerable_scratch"),
                          (relative, "lifecycle_metadata")):
        present, containment = obs.existence(logical)
        rows.append(facts_row(producer, owner["run_id"], logical, kind, at,
            schema=owner["schema_version"], source=owner["source_digest"],
            state="completed", outcome="success", original="completed",
            existence=present, containment=containment, ownership="partial",
            sensitivity="routine" if kind == "regenerable_scratch" else "potentially_sensitive",
            anchor=owner["completed_at"], evidence=[oh],
            signals={**signals, "audit_hold": kind == "lifecycle_metadata"}))
    return rows


def validation_rows(obs, relative, at):
    value, rh = obs.read(relative, 16 * 1024)
    if (value.get("schema_version") != "pocketlab-lite.p4-validation-receipt/v1"
            or value.get("execution_authorization") is not False
            or value.get("reference_complete") is not False
            or value.get("sensitivity") != "restricted"
            or value.get("outcome") not in {"success", "failure"}
            or not re.fullmatch(r"[a-f0-9]{64}", str(value.get("record_digest")))):
        raise PolicyError("P4_VALIDATION_RECEIPT_INVALID")
    outcome = value["outcome"]
    present, containment = obs.existence(relative)
    return [facts_row("security-assurance", value["record_digest"], relative,
        "security_evidence", at, schema=value["schema_version"], source=value.get("source_commit"),
        state="completed" if outcome == "success" else "failed", outcome=outcome,
        original=outcome, existence=present, containment=containment, ownership="partial",
        sensitivity="restricted", anchor=value.get("completed_at"), evidence=[rh],
        signals={"audit_hold": True, "reference_incomplete": True, "investigation_hold": outcome == "failure"})]


def cache_generation_rows(obs, relative, at):
    owner, oh = obs.read(relative, 16 * 1024)
    validate_schema("p4-cache-generation", owner)
    root = str(Path(relative).parent)
    run = Path(relative).parent.name
    if owner["record_type"] != "owner" or owner["run_id"] != run:
        raise PolicyError("P4_CACHE_GENERATION_OWNER_MISMATCH")
    terminal = None
    evidence = [oh]
    try:
        terminal, th = obs.read(root + "/terminal.json", 16 * 1024)
        validate_schema("p4-cache-generation", terminal)
        if (terminal["record_type"] != "terminal" or terminal["run_id"] != run
                or terminal["owner_digest"] != digest(owner)
                or terminal["schema_version"] != owner["schema_version"]
                or terminal.get("method") != owner.get("method")
                or instant(terminal["completed_at"]) < instant(owner["created_at"])
                or terminal["upstream_and_offline_verified"] != (terminal["outcome"] == "verified")
                or (terminal["outcome"] == "verified" and (not terminal["artifact_sha256"] or not terminal["artifact_bytes"]))):
            raise PolicyError("P4_CACHE_GENERATION_TERMINAL_CONFLICT")
        evidence.append(th)
    except FileNotFoundError:
        pass
    rows = []
    for logical, kind in [(root, "reusable_cache"), (relative, "lifecycle_metadata")] + ([(root + "/terminal.json", "lifecycle_metadata")] if terminal else []):
        present, containment = obs.existence(logical)
        rows.append(facts_row("developer-tool-cache", run, logical, kind, at,
            schema=owner["schema_version"], source=owner["tool_contract_digest"],
            state="owner_review_required", outcome="unknown",
            original=terminal["outcome"] if terminal else "owner-only",
            existence=present, containment=containment, ownership="partial",
            sensitivity="potentially_sensitive", anchor=owner["created_at"], evidence=evidence,
            signals={"reference_incomplete": True, "process_identity_uncertain": True,
                     "receipt_missing": terminal is None, "audit_hold": kind == "lifecycle_metadata"}))
    # Historical proof of upstream and offline verification is not current
    # regeneration authority, and does not establish external reader closure.
    return rows


def tool_receipt_rows(obs, relative, at):
    value, rh = obs.read(relative, 16 * 1024)
    tool = Path(relative).stem
    if (value.get("tool") != tool or not isinstance(value.get("version"), str)
            or not re.fullmatch(r"[a-f0-9]{64}", str(value.get("sha256")))):
        raise PolicyError("P4_TOOL_RECEIPT_INVALID")
    # Installation receipts are not evidence of current executable identity,
    # upstream availability, inactive readers or regenerability.
    present, containment = obs.existence(relative)
    return [facts_row("developer-tool-cache", digest([tool, value["version"], value["sha256"]]),
        relative, "lifecycle_metadata", at, schema="p4-tool-receipt/v1",
        source=value["sha256"], state="owner_review_required", outcome="unknown",
        original="installation-receipt", existence=present, containment=containment,
        ownership="partial", sensitivity="potentially_sensitive", evidence=[rh],
        signals={"audit_hold": True, "reference_incomplete": True, "process_identity_uncertain": True})]


def observe_selected(root, relatives, at):
    if not 1 <= len(relatives) <= MAX_SELECTED or len(set(relatives)) != len(relatives):
        raise PolicyError("OBSERVATION_SELECTION_LIMIT")
    instant(at)
    rows = []
    try:
        obs = LocalObservation(root)
    except (OSError, PolicyError):
        obs = None
    for relative in sorted(relatives):
        if not safe_path(relative):
            raise PolicyError("OBSERVATION_PATH_INVALID")
        adapter = None
        if re.fullmatch(re.escape(DOCS) + r"/manifests/[a-f0-9]{32}\.json", relative):
            adapter = docs_rows
        elif re.fullmatch(re.escape(QUAL) + r"/[A-Za-z0-9_.-]+/qualification-run\.json", relative):
            adapter = qualification_rows
        elif re.fullmatch(r"\.pocketlab-dev/validation/coordinated-runtime-[a-f0-9]{40,64}/coordinated-runtime-preflight\.json", relative):
            adapter = coordinated_rows
        elif re.fullmatch(r"\.pocketlab-dev/validation/coordinated-runtime/runs/[a-f0-9]{24}/owner\.json", relative):
            adapter = coordinated_run_rows
        elif re.fullmatch(re.escape(RELEASES) + r"/p4-developer-packages/[a-f0-9]{32}/owner\.json", relative):
            adapter = developer_package_rows
        elif re.fullmatch(re.escape(RELEASES) + r"/[A-Za-z0-9_.-]+/pocketlab-source-provenance\.json", relative):
            adapter = release_rows
        elif re.fullmatch(r"\.pocketlab-dev/browser-runs/[a-f0-9]{32}/owner\.json", relative):
            adapter = browser_rows
        elif re.fullmatch(r"(?:\.pocketlab-dev/validation/docs-scratch/p4-summaries|\.pocketlab-dev/browser-summaries)/[a-f0-9]{32}/owner\.json", relative):
            adapter = summary_rows
        elif re.fullmatch(r"(?:\.pocketlab-dev/validation/p4-validation-summaries|\.pocketlab-dev/qualification-components/summaries|\.pocketlab-dev/validation/coordinated-runtime/p4-summaries)/[a-f0-9]{32}/owner\.json", relative):
            adapter = component_rows
        elif re.fullmatch(r"(?:\.pocketlab-dev/validation/docs-scratch/p4-report-trees|\.pocketlab-dev/browser-report-trees)/[a-f0-9]{32}/owner\.json", relative):
            adapter = report_rows
        elif re.fullmatch(r"\.pocketlab-dev/validation/p4-receipts/[a-f0-9]{32}\.json", relative):
            adapter = validation_rows
        elif re.fullmatch(r"\.pocketlab-dev/tools/p4-cache-generations/[a-f0-9]{32}/owner\.json", relative):
            adapter = cache_generation_rows
        elif re.fullmatch(r"\.pocketlab-dev/tools/documentation-security/receipts/[A-Za-z0-9_.-]+\.json", relative):
            adapter = tool_receipt_rows
        if obs is None or adapter is None:
            rows.append(unknown(relative, at, "unsupported"))
            continue
        try:
            rows.extend(adapter(obs, relative, at))
        except (FileNotFoundError, OSError, PolicyError, TypeError, AttributeError, KeyError, ValueError) as exc:
            rows.append(unknown(relative, at, "missing" if isinstance(exc, FileNotFoundError) else "invalid"))
    return {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": rows,
            "references": [], "capacity": {"physical_host": None, "guest": None, "nas": None},
            "inventory_complete": False, "operation": {"kind": "routine", "estimated_peak_bytes": None}}
