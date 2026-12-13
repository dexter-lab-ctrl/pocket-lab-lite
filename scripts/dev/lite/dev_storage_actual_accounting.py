"""Bounded actual-producer filesystem accounting for P4 lifecycle cases.

This module is deliberately narrower than the virtual Q8-003 allocator.  It
measures the exact, descriptor-bound case roots with ``st_blocks`` on a
supported local filesystem and enforces source-owned incremental budgets.  It
does not claim device-level physical allocation, metadata/journal attribution,
or shared-service attribution.  Those claims remain unavailable unless a
separately administered backing boundary is supplied.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import re
import stat
import time

import dev_storage_fs as fs
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, relative_dir, require_private


VERSION = "pocketlab-lite.p4-actual-accounting/v1"
OBSERVER = "descriptor-bound-local-filesystem-blocks/v1"
FILESYSTEM_STATUS = "bounded_local_filesystem_blocks_sampled"
PEAK_SEMANTICS = "sampled_transition_high_water"
SUPPORTED_FILESYSTEMS = frozenset({"ext4"})
MAX_ROOTS = 8
MAX_SAMPLES = 4096
PARTIAL_RE = re.compile(r"^\.partial-[a-f0-9]{16,64}$")
ROOT_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,128}$")
HEX64 = re.compile(r"^[a-f0-9]{64}$")
OBSERVATION_DIRECTORY = "observations"


def observation_root(output):
    """Return the immutable observation sub-root of a case evidence directory.

    Final receipt envelopes are written after accounting is finalized. Keeping
    them outside this measured root avoids a self-referential terminal
    allocation while the enclosing cgroup and output budget still account for
    their execution and bytes.
    """
    output = Path(output)
    if not output.is_absolute() or output.name in {"", ".", ".."}:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_INVALID")
    return output / OBSERVATION_DIRECTORY


def effect_digest(observation):
    """Digest lifecycle identity without creating a resource/effect cycle."""
    if not isinstance(observation, dict):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EFFECT_REQUIRED")
    return p.digest({key: value for key, value in observation.items()
                     if key not in {"observation_digest", "resource_observation_identity"}})


def _mount_type(fd):
    """Return the kernel filesystem type for an already opened descriptor."""
    wanted = str(fs.mount_id(fd))
    try:
        raw = Path("/proc/self/mountinfo").read_text(encoding="ascii")
    except (OSError, UnicodeError) as exc:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_MOUNT_INFO_UNAVAILABLE") from exc
    for line in raw.splitlines():
        fields = line.split(" - ", 1)
        if len(fields) != 2:
            continue
        left = fields[0].split()
        if left and left[0] == wanted:
            right = fields[1].split()
            if not right:
                break
            return right[0]
    raise p.PolicyError("P4_ACTUAL_ACCOUNTING_MOUNT_INFO_UNAVAILABLE")


def _safe_path(path):
    path = Path(path)
    if (not path.is_absolute() or path == Path("/") or
            not ROOT_NAME_RE.fullmatch(path.name)):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_INVALID")
    return path


@contextmanager
def _opened_root(path):
    path = _safe_path(path)
    with absolute_dir(path.parent) as parent:
        with relative_dir(parent, path.name) as fd:
            require_private(fd)
            if not stat.S_ISDIR(os.fstat(fd).st_mode):
                raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_INVALID")
            yield parent, path.name, fd


def _describe(path):
    path = _safe_path(path)
    with _opened_root(path) as (_, _, fd):
        info = fs.identity(fd)
        fstype = _mount_type(fd)
        if fstype not in SUPPORTED_FILESYSTEMS:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_FILESYSTEM_UNSUPPORTED")
        return {
            "path_digest": p.digest(str(path)),
            "root_identity": p.digest(info),
            "filesystem_identity": p.digest({"device": info["device"], "mount": info["mount"],
                                               "filesystem_type": fstype}),
            "device": info["device"],
            "mount": info["mount"],
            "filesystem_type": fstype,
        }


def _measure_path(path):
    path = _safe_path(path)
    with _opened_root(path) as (parent, name, fd):
        described = _describe(path)
        measured = fs.measure(parent, name)
        if not measured["complete"] or measured["allocated_bytes"] is None:
            raise p.PolicyError(measured.get("reason") or "P4_ACTUAL_ACCOUNTING_MEASUREMENT_INCOMPLETE")
        return {
            **{key: described[key] for key in
               ("path_digest", "root_identity", "filesystem_identity", "filesystem_type")},
            "apparent_bytes": measured["apparent_bytes"],
            "allocated_bytes": measured["allocated_bytes"],
            "fingerprint": measured["fingerprint"],
            "entries": measured["entries"],
        }


def _partial_allocation(path):
    """Measure P3 staging entries without treating the whole archive as staging."""
    path = _safe_path(path)
    total = 0
    entries = 0
    with _opened_root(path) as (_, _, fd):
        names = []
        with os.scandir(fd) as children:
            for child in children:
                if len(names) >= fs.MAX_ENTRIES:
                    raise p.PolicyError("P4_ACTUAL_ACCOUNTING_MEASUREMENT_LIMIT")
                if PARTIAL_RE.fullmatch(child.name):
                    names.append(child.name)
        for name in sorted(names):
            value = fs.measure(fd, name)
            if not value["complete"] or value["allocated_bytes"] is None:
                raise p.PolicyError(value.get("reason") or "P4_ACTUAL_ACCOUNTING_STAGING_UNCERTAIN")
            total += value["allocated_bytes"]
            entries += value["entries"]
    return {"allocated_bytes": total, "entries": entries}


def prepare_case_roots(root):
    """Create only the case-owned managed roots used by supported producers."""
    root = Path(root)
    if not root.is_absolute() or not root.name.startswith("pocketlab-p4-qualification-"):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_WORKSPACE_INVALID")
    with absolute_dir(root) as fd:
        with relative_dir(fd, ".pocketlab-dev", create=True, private=True):
            pass
        with relative_dir(fd, ".pocketlab-dev/tmp", create=True, private=True):
            pass


class Scope:
    def __init__(self, *, root, case_id, qualification_run_id, source_head,
                 source_tree, binding, operation, roots, budget, deadline):
        if not re.fullmatch(r"Q(?:[0-9]|1[0-2])-[0-9]{3}", case_id):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_CASE_INVALID")
        if not re.fullmatch(r"[a-f0-9]{32}", qualification_run_id):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_RUN_INVALID")
        if operation not in {"archive", "restore", "quarantine", "retire", "recover"}:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_OPERATION_INVALID")
        self.root = Path(root)
        if not self.root.is_absolute() or not self.root.name.startswith("pocketlab-p4-qualification-"):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_WORKSPACE_INVALID")
        if not isinstance(binding, dict):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_BINDING_INVALID")
        if len(roots) < 2 or len(roots) > MAX_ROOTS:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_LIMIT")
        labels = [label for label, _ in roots]
        if len(labels) != len(set(labels)) or any(not ROOT_NAME_RE.fullmatch(label.replace("_", "-")[:128]) for label in labels):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_INVALID")
        self.budget = dict(budget)
        self.case_binding = {
            "case_id": case_id,
            "qualification_run_id": qualification_run_id,
            "source_head": source_head,
            "source_tree": source_tree,
            "binding_digest": p.digest(binding),
            "producer_id": binding.get("producer_id"),
            "artifact_class": binding.get("artifact_class"),
            "profile_id": binding.get("profile_id"),
            "assurance_profile": self.budget.get("assurance_profile"),
            "assurance_classification": self.budget.get("assurance_classification"),
            "operation": operation,
            "producer_run_id": None,
            "artifact_generation": None,
            "qualification_context_digest": None,
        }
        self.deadline = deadline
        self.started = time.monotonic()
        self.samples = 0
        self.roots = []
        for label, path in roots:
            path = _safe_path(path)
            description = _describe(path)
            self.roots.append((label, path, description))
        if len({(row[2]["device"], row[2]["mount"]) for row in self.roots}) != 1:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_FILESYSTEM_BOUNDARY_CHANGED")
        paths = [path for _, path, _ in self.roots]
        if any(a == b or a.is_relative_to(b) or b.is_relative_to(a)
               for index, a in enumerate(paths) for b in paths[index + 1:]):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_OVERLAP")
        identities = [row[2]["root_identity"] for row in self.roots]
        if len(identities) != len(set(identities)):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_ALIAS")
        self.boundary_identity = p.digest([
            {"label": label, **description} for label, _, description in self.roots
        ])
        self.scope_identity = p.digest({"case": self.case_binding, "boundary": self.boundary_identity})
        self.baseline = self._snapshot()
        producer_path = next(path for label, path, _ in self.roots if label == "producer_state")
        archive_path = next(path for label, path, _ in self.roots if label == "archive_restore")
        self._temporary_before = _measure_path(producer_path / "tmp")["allocated_bytes"]
        self._staging_before = _partial_allocation(archive_path)["allocated_bytes"]
        self.terminal = None
        self.peak = self._totals(self.baseline)
        self.samples = 1
        self.finalized = False
        self.effect_binding = None

    def _check_deadline(self):
        if self.deadline is not None and time.monotonic() >= self.deadline:
            raise p.PolicyError("P4_CASE_DEADLINE_EXCEEDED")
        if self.samples > MAX_SAMPLES:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_SAMPLE_LIMIT")

    def _snapshot(self):
        self._check_deadline()
        rows = []
        for label, path, initial in self.roots:
            current = _measure_path(path)
            if (current["root_identity"] != initial["root_identity"] or
                    current["filesystem_identity"] != initial["filesystem_identity"] or
                    current["filesystem_type"] != initial["filesystem_type"]):
                raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_CHANGED")
            rows.append({"label": label, **current})
        return {"roots": rows, "digest": p.digest(rows)}

    @staticmethod
    def _totals(snapshot):
        rows = snapshot["roots"]
        return {
            "apparent": sum(row["apparent_bytes"] for row in rows),
            "allocated": sum(row["allocated_bytes"] for row in rows),
        }

    @staticmethod
    def _by_label(snapshot, label):
        rows = [row for row in snapshot["roots"] if row["label"] == label]
        return rows[0]["allocated_bytes"] if rows else 0

    def _category_values(self, snapshot):
        producer = self._by_label(snapshot, "producer_state")
        before_producer = self._by_label(self.baseline, "producer_state")
        temporary_path = next(path for label, path, _ in self.roots if label == "producer_state") / "tmp"
        temporary = _measure_path(temporary_path)["allocated_bytes"]
        before_temporary = self._temporary_before
        archive = self._by_label(snapshot, "archive_restore")
        before_archive = self._by_label(self.baseline, "archive_restore")
        archive_path = next(path for label, path, _ in self.roots if label == "archive_restore")
        staging = _partial_allocation(archive_path)["allocated_bytes"]
        return {
            "temporary": max(0, temporary - before_temporary),
            "staging": max(0, staging - self._staging_before),
            "archive_restore": max(0, archive - before_archive),
            "producer_state": max(0, producer - before_producer),
        }

    def sample(self):
        self._check_deadline()
        current = self._snapshot()
        totals = self._totals(current)
        baseline_totals = self._totals(self.baseline)
        if totals["allocated"] < 0:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_COUNTER_INVALID")
        self.peak["apparent"] = max(self.peak["apparent"], totals["apparent"])
        self.peak["allocated"] = max(self.peak["allocated"], totals["allocated"])
        categories = self._category_values(current)
        for key, value in categories.items():
            self.peak[key] = max(self.peak.get(key, 0), value)
        self.samples += 1
        if self.peak["allocated"] - baseline_totals["allocated"] > self.budget["aggregate_storage_bytes"]:
            raise p.PolicyError("P4_CASE_STORAGE_BUDGET_EXCEEDED")
        if self.peak.get("temporary", 0) > self.budget["temporary_storage_bytes"]:
            raise p.PolicyError("P4_CASE_TEMPORARY_STORAGE_BUDGET_EXCEEDED")
        if self.peak.get("staging", 0) > self.budget["staging_storage_bytes"]:
            raise p.PolicyError("P4_CASE_STAGING_STORAGE_BUDGET_EXCEEDED")
        if self.peak.get("archive_restore", 0) > self.budget["archive_restore_storage_bytes"]:
            raise p.PolicyError("P4_CASE_ARCHIVE_STORAGE_BUDGET_EXCEEDED")
        return current

    def bind_artifact(self, producer_run_id, artifact_generation):
        if (not re.fullmatch(r"[a-f0-9]{32}", str(producer_run_id)) or
                not re.fullmatch(r"[a-f0-9]{32}", str(artifact_generation))):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_GENERATION_INVALID")
        self.case_binding["producer_run_id"] = producer_run_id
        self.case_binding["artifact_generation"] = artifact_generation
        self.scope_identity = p.digest({"case": self.case_binding, "boundary": self.boundary_identity})

    def bind_context(self, context):
        if not isinstance(context, dict) or not isinstance(context.get("body"), dict):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_CONTEXT_INVALID")
        self.case_binding["qualification_context_digest"] = p.digest(context)
        self.scope_identity = p.digest({"case": self.case_binding, "boundary": self.boundary_identity})

    def finish(self, *, resource_scope_identity, lifecycle_observation):
        if self.finalized:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ALREADY_FINALIZED")
        if self.case_binding["producer_run_id"] is None:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_GENERATION_REQUIRED")
        if (not isinstance(resource_scope_identity, str) or
                not re.fullmatch(r"[a-f0-9]{64}", resource_scope_identity)):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_RESOURCE_SCOPE_REQUIRED")
        if not isinstance(lifecycle_observation, dict):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EFFECT_REQUIRED")
        required = ("operation_id", "plan_id", "receipt_digest", "effect",
                    "producer_id", "producer_run_id", "artifact_generation", "artifact_class", "profile_id",
                    "action", "artifact_id", "source_state", "destination_state",
                    "source_before", "source_after", "member_digest",
                    "destination_identity")
        if any(name not in lifecycle_observation for name in required):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EFFECT_BINDING_REQUIRED")
        if any(not lifecycle_observation.get(name) for name in (
                "operation_id", "plan_id", "receipt_digest", "effect", "producer_id",
                "producer_run_id", "artifact_generation", "artifact_class", "profile_id", "action", "artifact_id",
                "source_state", "destination_state")):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EFFECT_BINDING_REQUIRED")
        if lifecycle_observation["action"] != self.case_binding["operation"]:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_OPERATION_CHANGED")
        if lifecycle_observation["producer_run_id"] != self.case_binding["producer_run_id"]:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_GENERATION_CHANGED")
        if lifecycle_observation["artifact_generation"] != self.case_binding["artifact_generation"]:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_GENERATION_CHANGED")
        if lifecycle_observation["producer_id"] != self.case_binding["producer_id"]:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_PRODUCER_CHANGED")
        if lifecycle_observation["artifact_class"] != self.case_binding["artifact_class"] or lifecycle_observation["profile_id"] != self.case_binding["profile_id"]:
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_PROFILE_CHANGED")
        self.sample()
        self.terminal = self._snapshot()
        self.effect_binding = {
            "operation_id": lifecycle_observation["operation_id"],
            "plan_id": lifecycle_observation["plan_id"],
            "receipt_digest": lifecycle_observation["receipt_digest"],
            "effect_observation_digest": effect_digest(lifecycle_observation),
            "action": lifecycle_observation["action"],
            "artifact_id": lifecycle_observation["artifact_id"],
            "source_state": lifecycle_observation["source_state"],
            "destination_state": lifecycle_observation["destination_state"],
            "source_before": lifecycle_observation["source_before"],
            "source_after": lifecycle_observation["source_after"],
            "member_digest": lifecycle_observation["member_digest"],
            "destination_identity": lifecycle_observation["destination_identity"],
            "effect": lifecycle_observation["effect"],
        }
        self.finalized = True
        result = self.observation(resource_scope_identity=resource_scope_identity)
        result["status"] = "finalized"
        return result

    def observation(self, *, resource_scope_identity=None):
        if self.terminal is None:
            current = self._snapshot()
        else:
            current = self.terminal
        initial = self._totals(self.baseline)
        terminal = self._totals(current)
        return {
            "schema_version": VERSION,
            "status": "finalized" if self.finalized else "open",
            "observer_authority": OBSERVER,
            "scope_identity": self.scope_identity,
            "boundary_identity": self.boundary_identity,
            "resource_scope_identity": resource_scope_identity,
            "filesystem_type": self.roots[0][2]["filesystem_type"],
            "measurement_complete": True,
            "peak_semantics": PEAK_SEMANTICS,
            "samples": self.samples,
            "initial": {**initial, "roots": self.baseline["roots"], "digest": self.baseline["digest"]},
            "terminal": {**terminal, "roots": current["roots"], "digest": current["digest"]},
            "peaks": {
                "aggregate_absolute_bytes": self.peak["allocated"],
                "aggregate_incremental_bytes": max(0, self.peak["allocated"] - initial["allocated"]),
                "temporary_bytes": self.peak.get("temporary", 0),
                "staging_bytes": self.peak.get("staging", 0),
                "archive_restore_bytes": self.peak.get("archive_restore", 0),
                "producer_state_bytes": self.peak.get("producer_state", 0),
            },
            "root_inventory_digest": p.digest([self.baseline, current]),
            # This is an exact observation of the listed descriptor-bound
            # roots, not a claim about every process phase or device block.
            "coverage_status": "case_owned_filesystem_roots_only",
            "physical_backing_allocation_measured": False,
            "physical_backing_status": "unavailable_without_dedicated_boundary",
            "service_attribution_status": "not_applicable_local_case",
            "metadata_journal_attribution": "not_measured",
            "unsupported_conditions": [
                "physical_backing_allocation",
                "metadata_and_journal_allocation",
                "shared_service_overhead",
                "continuous_device_reserve_enforcement",
                "sampled_peak_not_enforcement_grade",
                "collector_and_signer_resource_phases",
                "open_but_unlinked_files",
                "reflinks_and_shared_extents",
                "external_writers",
            ],
            "case_binding": self.case_binding,
            "effect_binding": self.effect_binding,
        }


def begin(*, root, case_id, qualification_run_id, source_head, source_tree,
          binding, operation, output, archive_root, context_parent, budget,
          deadline):
    prepare_case_roots(root)
    roots = [("producer_state", Path(root) / ".pocketlab-dev"),
             ("archive_restore", Path(archive_root)),
             ("evidence_output", Path(output))]
    if context_parent is not None:
        candidate = Path(context_parent)
        if candidate not in {path for _, path in roots}:
            roots.append(("qualification_context", candidate))
    return Scope(root=root, case_id=case_id, qualification_run_id=qualification_run_id,
                 source_head=source_head, source_tree=source_tree, binding=binding,
                 operation=operation, roots=roots, budget=budget, deadline=deadline)


def verify_terminal_readback(value, *, root, archive_root, output=None,
                             context_parent=None):
    """Re-observe the exact lifecycle roots during independent signing.

    The evidence output is part of the descriptor-bound case-owned boundary.
    Lifecycle producer state, archive/restore state, evidence output and the
    qualification-context parent remain immutable readback boundaries.
    """
    if not isinstance(value, dict) or value.get("schema_version") != VERSION:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_REQUIRED")
    paths = [("producer_state", Path(root) / ".pocketlab-dev"),
             ("archive_restore", Path(archive_root))]
    if output is not None:
        paths.append(("evidence_output", Path(output)))
    if context_parent is not None:
        candidate = Path(context_parent)
        if candidate not in {path for _, path in paths}:
            paths.append(("qualification_context", candidate))
    expected_roots = value.get("terminal", {}).get("roots")
    if not isinstance(expected_roots, list) or len(expected_roots) != len(paths):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_TERMINAL_READBACK_REQUIRED")
    current = []
    for label, path in paths:
        row = {"label": label, **_measure_path(path)}
        current.append(row)
    if current != expected_roots:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_TERMINAL_CHANGED")
    if p.digest(current) != value["terminal"].get("digest"):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_TERMINAL_CHANGED")
    return True


def verify_observation(value, expected, *, lifecycle_observation):
    """Verify finalized actual accounting without accepting physical claims."""
    if not isinstance(value, dict) or value.get("schema_version") != VERSION:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_REQUIRED")
    if value.get("status") != "finalized" or value.get("observer_authority") != OBSERVER:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_INCOMPLETE")
    if value.get("peak_semantics") != PEAK_SEMANTICS:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_PEAK_SEMANTICS_UNSUPPORTED")
    if value.get("coverage_status") != "case_owned_filesystem_roots_only":
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_COVERAGE_INVALID")
    if value.get("physical_backing_allocation_measured") is not False:
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_PHYSICAL_CLAIM_UNSUPPORTED")
    if value.get("physical_backing_status") != "unavailable_without_dedicated_boundary":
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_PHYSICAL_BOUNDARY_INVALID")
    if value.get("service_attribution_status") != "not_applicable_local_case":
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_SERVICE_BOUNDARY_INVALID")
    if (value.get("filesystem_type") != "ext4"
            or value.get("measurement_complete") is not True
            or not isinstance(value.get("samples"), int)
            or value["samples"] < 2):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_INCOMPLETE")
    binding = value.get("case_binding")
    if not isinstance(binding, dict) or any(binding.get(key) != expected.get(key) for key in (
            "case_id", "qualification_run_id", "source_head", "source_tree",
            "binding_digest", "producer_id", "artifact_class", "profile_id",
            "operation", "producer_run_id", "artifact_generation")):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_BINDING_CHANGED")
    if ("assurance_profile" in expected
            and binding.get("assurance_profile") != expected.get("assurance_profile")):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ASSURANCE_CHANGED")
    if binding.get("qualification_context_digest") != expected.get("qualification_context_digest"):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_CONTEXT_CHANGED")
    if value.get("resource_scope_identity") != expected.get("resource_scope_identity"):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_RESOURCE_SCOPE_CHANGED")
    effect = value.get("effect_binding")
    if (not isinstance(effect, dict)
            or effect.get("effect_observation_digest") != effect_digest(lifecycle_observation)):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EFFECT_CHANGED")
    if any(effect.get(key) != lifecycle_observation.get(source)
           for key, source in (("operation_id", "operation_id"),
                               ("plan_id", "plan_id"),
                               ("receipt_digest", "receipt_digest"),
                               ("action", "action"),
                               ("artifact_id", "artifact_id"),
                               ("source_state", "source_state"),
                               ("destination_state", "destination_state"),
                               ("source_before", "source_before"),
                               ("source_after", "source_after"),
                               ("member_digest", "member_digest"),
                               ("destination_identity", "destination_identity"),
                               ("effect", "effect"))):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EFFECT_CHANGED")
    if effect.get("action") != binding.get("operation"):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_OPERATION_CHANGED")
    if any(value.get(key) != expected.get(key) for key in ("scope_identity", "boundary_identity")):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_SCOPE_CHANGED")
    initial, terminal, peaks = value.get("initial"), value.get("terminal"), value.get("peaks")
    if (not isinstance(initial, dict) or not isinstance(terminal, dict)
            or not isinstance(peaks, dict)):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_INCOMPLETE")
    states = []
    for state in (initial, terminal):
        roots = state.get("roots")
        if (not isinstance(roots, list) or not roots
                or len({row.get("label") for row in roots if isinstance(row, dict)}) != len(roots)
                or state.get("digest") != p.digest(roots)
                or state.get("allocated") != sum(row.get("allocated_bytes", -1) for row in roots)
                or state.get("apparent") != sum(row.get("apparent_bytes", -1) for row in roots)
                or any(not isinstance(row, dict)
                       or not isinstance(row.get("label"), str)
                       or not isinstance(row.get("root_identity"), str)
                       or not isinstance(row.get("filesystem_identity"), str)
                       or row.get("filesystem_type") != "ext4"
                       or not isinstance(row.get("path_digest"), str)
                       or not HEX64.fullmatch(row["path_digest"])
                       or not isinstance(row.get("fingerprint"), str)
                       or not HEX64.fullmatch(row["fingerprint"])
                       or type(row.get("entries")) is not int
                       or row["entries"] < 1
                       or not isinstance(row.get("allocated_bytes"), int)
                       or row["allocated_bytes"] < 0
                       or not isinstance(row.get("apparent_bytes"), int)
                       or row["apparent_bytes"] < 0
                       for row in roots)):
            raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_INCOMPLETE")
        states.append(roots)
    if ([row["label"] for row in states[0]] != [row["label"] for row in states[1]]
            or not {"producer_state", "archive_restore", "evidence_output"}.issubset(
                {row["label"] for row in states[0]})
            or any(before["root_identity"] != after["root_identity"]
                   or before["filesystem_identity"] != after["filesystem_identity"]
                   for before, after in zip(states[0], states[1]))
            or value.get("root_inventory_digest") != p.digest([
                {"roots": initial["roots"], "digest": initial["digest"]},
                {"roots": terminal["roots"], "digest": terminal["digest"]}])):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_ROOT_CHANGED")
    peak_keys = ("aggregate_absolute_bytes", "aggregate_incremental_bytes",
                 "temporary_bytes", "staging_bytes", "archive_restore_bytes",
                 "producer_state_bytes")
    if (any(not isinstance(peaks.get(key), int) or peaks[key] < 0 for key in peak_keys)
            or peaks["aggregate_absolute_bytes"] < terminal["allocated"]):
        raise p.PolicyError("P4_ACTUAL_ACCOUNTING_EVIDENCE_INCOMPLETE")
    return True
