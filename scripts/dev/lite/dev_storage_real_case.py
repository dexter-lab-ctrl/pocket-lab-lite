"""Explicit isolated qualification producer-observation lane.

No activation, archive/restore, retirement, live device, release or NAS.
The child proves publication by verifying newly generated ownership records;
a successful producer exit without its derivative is not sufficient.
"""
from __future__ import annotations

from contextlib import nullcontext
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_dependency_authority as dependencies
from dev_storage_fs import absolute_dir, hash_fd, identity, open_member, read_bounded, relative_dir, require_private
from dev_storage_qualification_preflight import preflight
from dev_storage_receipts import lock, record, reason
from dev_storage_summary_authority import PRODUCERS
from dev_storage_report_authority import BASES
import dev_storage_summary_authority as summaries
import dev_storage_report_authority as reports
import dev_storage_component_authority as components
import dev_storage_references as references
import dev_storage_tree as tree
from dev_storage_authority import workspace_identity, reject_tracked

LANES = {
    "docs": "pocketlab-lite.docs-playwright",
    "browser": "browser-tests",
    "validation": "security-assurance",
    "package": "source-packaging",
    "cache-github": "developer-tool-cache",
    "cache-pypi": "developer-tool-cache",
    "controller": "qualification-controller",
    "runtime": "coordinated-runtime",
}
READBACK_CONSUMER_ID = "p4-real-case-readback"
PRESERVATION_CONSUMER_ID = "p4-real-case-preservation"
ASSURANCE_REPORT_CONSUMER_ID = "p4-assurance-report-reader"
ASSURANCE_COMPARE_CONSUMER_ID = "p4-assurance-compare-reader"


def ensure_private_state_root(root):
    """Make the managed qualification state roots private before a producer runs.

    Some producer helpers create ``.pocketlab-dev`` with the process umask
    before their exact leaf namespaces are secured.  P3 reuses the same
    parent and its ``tmp`` child for durable lifecycle accounting, so normalize
    both owned, descriptor-opened roots before publication.  This never follows
    a symlink or changes a path outside the reviewed qualification checkout.
    """
    root = Path(root)
    with absolute_dir(root) as repo:
        with relative_dir(repo, ".pocketlab-dev", create=True) as state:
            info = os.fstat(state)
            if info.st_uid != os.geteuid():
                raise p.PolicyError("P4_REAL_CASE_STATE_OWNER_INVALID")
            if info.st_mode & 0o077:
                os.fchmod(state, 0o700)
                os.fsync(repo)
            require_private(state)
            with relative_dir(state, "tmp", create=True) as scratch:
                info = os.fstat(scratch)
                if info.st_uid != os.geteuid():
                    raise p.PolicyError("P4_REAL_CASE_STATE_OWNER_INVALID")
                if info.st_mode & 0o077:
                    os.fchmod(scratch, 0o700)
                    os.fsync(state)
                require_private(scratch)


def snapshot(root, base):
    with absolute_dir(root) as repo:
        try:
            with relative_dir(repo, base) as fd, lock(fd, shared=True):
                require_private(fd)
                result = set()
                with os.scandir(fd) as entries:
                    for index, entry in enumerate(entries):
                        if index >= 512:
                            raise p.PolicyError("P4_REAL_CASE_NAMESPACE_LIMIT")
                        if not re.fullmatch(r"[a-f0-9]{32}", entry.name) or not entry.is_dir(follow_symlinks=False):
                            raise p.PolicyError("P4_REAL_CASE_NAMESPACE_UNCERTAIN")
                        result.add(entry.name)
                return result
        except FileNotFoundError:
            return set()


def namespaces_for(lane):
    producer = LANES[lane]
    if lane in {"cache-github", "cache-pypi"}:
        from dev_storage_cache_payload import NAMESPACE
        return [(NAMESPACE, "p4-cache-payload-owner", profiles.CACHE_CLASS, profiles.CACHE)]
    if lane == "package":
        from dev_storage_package_producer import NAMESPACE
        return [(NAMESPACE, "p4-developer-package", profiles.PACKAGE_CLASS, profiles.PACKAGE)]
    if lane in {"validation", "controller", "runtime"}:
        return [(profiles.COMPONENTS[producer][1], "p4-component-owner",
                 profiles.COMPONENTS[producer][0], profiles.SMALL)]
    return [(PRODUCERS[producer], "p4-summary-owner", "deterministic-completion-summary", profiles.SMALL),
            (BASES[producer], "p4-report-owner", "sanitized-test-report-tree", profiles.TREE)]


def namespace_snapshot(root, lane):
    return {base: snapshot(root, base) for base, _, _, _ in namespaces_for(lane)}


def readback(root, lane, runs, expected_head):
    """Descriptor-bound actual producer artifacts; no operation admission."""
    if len(runs) != len(namespaces_for(lane)) or len(set(runs)) != 1:
        raise p.PolicyError("P4_REAL_CASE_PUBLICATION_UNCERTAIN")
    producer = LANES[lane]
    observed = []
    with absolute_dir(root) as repo:
        workspace = workspace_identity(root, repo)
        targets = [(base, run) for (base, _, _, _), run in zip(namespaces_for(lane), runs)]
        with references.consumer_read_leases(
                repo, targets, consumer_id=READBACK_CONSUMER_ID,
                dependency_root=root) as leased:
            for (base, schema, artifact_class, profile), run in zip(namespaces_for(lane), runs):
                if not re.fullmatch(r"[a-f0-9]{32}", run):
                    raise p.PolicyError("P4_REAL_CASE_PUBLICATION_UNCERTAIN")
                reject_tracked(root / base / run)
                namespace, fd = leased[(base, run)]
                namespace_identity = identity(namespace)
                with nullcontext(fd) as fd:
                    if lane in {"cache-github", "cache-pypi"}:
                        import dev_storage_cache_payload as cache
                        original, terminal, owner, measured = cache.readback(root, repo, fd, run)
                        dependency = dependencies.require_publication(root, original)
                        expected_tool = "syft" if lane == "cache-github" else "semgrep"
                        if (owner["source_commit"] != expected_head or original["tool_id"] != expected_tool
                                or original.get("method", "github-release") != ("github-release" if lane == "cache-github" else "pypi-venv")):
                            raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        observed.append({"artifact_class": artifact_class, "profile_id": profile, "run_id": run,
                            "owner_digest": p.digest(owner), "reference_digest": p.digest([original, terminal, owner["proof_digest"]]),
                            "source_digest": p.digest([owner["source_commit"], owner["source_tree"], original["tool_contract_digest"]]),
                            "dependency_digest": dependency["relation_id"],
                            "allocation_identity": owner["payload_identity"], "root_identity": owner["root_identity"],
                            "content_digest": owner["member_digest"], "inventory_digest": measured["fingerprint"],
                            "apparent_bytes": measured["apparent"], "allocated_bytes": measured["allocated"]})
                        with relative_dir(namespace, run, private=True) as current:
                            if p.digest(identity(current)) != owner["root_identity"]:
                                raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        with relative_dir(repo, base) as current:
                            if identity(current) != namespace_identity:
                                raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        continue
                    if lane == "package":
                        from dev_storage_package_authority import observe_package
                        owner = observe_package(root, repo, fd, run)
                        dependency = dependencies.require_publication(root, owner)
                        if owner["source_commit"] != expected_head:
                            raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        closure = record(fd, references.NAME, "p4-summary-reference-closure")
                        if closure != references.expected(owner):
                            raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        with profiles.scope(profile), open_member(fd, "developer-source.tar.gz", private=True) as payload:
                            measured = tree.observe(payload, "developer-source.tar.gz")
                            if measured["members"] != owner["members"]:
                                raise p.PolicyError("P4_REAL_CASE_PAYLOAD_CHANGED")
                            observed.append({
                                "artifact_class": artifact_class, "profile_id": profile, "run_id": run,
                                "owner_digest": p.digest(owner), "reference_digest": p.digest(closure),
                                "source_digest": owner["source_digest"], "allocation_identity": p.digest(identity(payload)),
                                "dependency_digest": dependency["relation_id"],
                                "root_identity": owner["root_identity"], "content_digest": p.digest(measured["members"]),
                                "inventory_digest": measured["fingerprint"], "apparent_bytes": measured["apparent"],
                                "allocated_bytes": measured["allocated"],
                            })
                        with relative_dir(namespace, run, private=True) as current:
                            if p.digest(identity(current)) != owner["root_identity"]:
                                raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        with relative_dir(repo, base) as current:
                            if identity(current) != namespace_identity:
                                raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        continue
                    owner = record(fd, "owner.json", schema)
                    dependency = dependencies.require_publication(root, owner)
                    allocation_identity = identity(fd)
                    if (owner["producer_id"] != producer or owner["run_id"] != run
                            or owner["workspace"] != workspace or owner["profile"] != profile
                            or owner["root_identity"] != p.digest(allocation_identity)):
                        raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                    if schema == "p4-component-owner":
                        expected = components.expected(repo, root, fd, producer, owner["upstream_run_id"])
                        members = components.ComponentAuthority(root, producer).members(expected)
                        source_head = expected["source_commit"]
                        if lane == "controller":
                            parent, name = components.source_path(producer, owner["upstream_run_id"]).rsplit("/", 1)
                            with relative_dir(repo, parent) as source_fd:
                                value = record(source_fd, name, "p4-controller-cleanup-source")
                            if value["baseline_commit"] != controller_baseline(root, expected_head):
                                raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                        if lane == "runtime":
                            from dev_storage_runtime_provenance import NAMESPACE
                            with relative_dir(repo, NAMESPACE + "/" + owner["upstream_run_id"]) as source_fd:
                                original = record(source_fd, "owner.json", "p4-coordinated-run")
                                terminal = record(source_fd, "terminal.json", "p4-coordinated-run")
                            if (original["keep_root"] is not True or terminal["root_removed_at_completion"] is not False
                                    or terminal["services_stopped"] is not True):
                                raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                    elif schema == "p4-report-owner":
                        expected, _ = reports.expected_owner(repo, producer, run, fd)
                        members = expected["members"]
                    else:
                        completed, source = summaries._source_record(repo, producer, run)
                        raw = summaries._payload(producer, run, completed, source)
                        expected = {"schema_version": summaries.VERSION, "producer_id": producer,
                                    "run_id": run, "completed_at": completed, "source_digest": source,
                                    "workspace": workspace, "root_identity": p.digest(allocation_identity),
                                    "payload_digest": hashlib.sha256(raw).hexdigest(), "profile": profile}
                        members = summaries.SummaryAuthority(root, producer).members(expected)
                    if schema != "p4-component-owner":
                        if lane == "docs":
                            from dev_storage_adapters import DOCS
                            with relative_dir(repo, DOCS + "/manifests") as parent:
                                source_head = p.decode(read_bounded(parent, run + ".json", 64 * 1024, private=False))["repository"]["head_sha"]
                        else:
                            with relative_dir(repo, ".pocketlab-dev/browser-runs/" + run) as parent:
                                source_head = record(parent, "owner.json", "p4-browser-run")["source_commit"]
                    if owner != expected or source_head != expected_head:
                        raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                    closure = record(fd, references.NAME, "p4-summary-reference-closure")
                    if closure != references.expected(owner):
                        raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                    name = "report" if profile == profiles.TREE else "summary.json"
                    with profiles.scope(profile), open_member(fd, name, directory=profile == profiles.TREE, private=True) as payload:
                        measured = tree.observe(payload, name)
                        if measured["members"] != members:
                            raise p.PolicyError("P4_REAL_CASE_PAYLOAD_CHANGED")
                        observed.append({
                            "artifact_class": artifact_class, "profile_id": profile, "run_id": run,
                            "owner_digest": p.digest(owner), "reference_digest": p.digest(closure),
                            "source_digest": owner["source_digest"], "allocation_identity": p.digest(identity(payload)),
                            "dependency_digest": dependency["relation_id"],
                            "root_identity": p.digest(allocation_identity), "content_digest": p.digest(members),
                            "inventory_digest": measured["fingerprint"], "apparent_bytes": measured["apparent"],
                            "allocated_bytes": measured["allocated"],
                        })
                    with relative_dir(namespace, run, private=True) as current:
                        if identity(current) != allocation_identity:
                            raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
                with relative_dir(repo, base) as current:
                    if identity(current) != namespace_identity:
                        raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
    return {"producer": producer, "workspace": workspace, "source_head": expected_head, "artifacts": observed}


def _assurance_component_rows(root, runs, *, consumer_id):
    """Read sanitized validation summaries while holding the full C1 lease.

    Assurance report and comparison consumers are separate from producer
    readback.  The lease spans both descriptor-bound owner/payload reads and
    the complete comparison, so a caller cannot release the durable reference
    between the two observations.
    """
    if (not isinstance(runs, (list, tuple)) or not 1 <= len(runs) <= 2
            or len(set(runs)) != len(runs)
            or any(not re.fullmatch(r"[a-f0-9]{32}", run) for run in runs)):
        raise p.PolicyError("P4_ASSURANCE_READER_SCOPE_INVALID")
    producer = "security-assurance"
    base, schema, artifact_class, profile = namespaces_for("validation")[0]
    targets = [(base, run) for run in sorted(runs)]
    rows = []
    with absolute_dir(root) as repo, references.consumer_read_leases(
            repo, targets, consumer_id=consumer_id, dependency_root=root) as leased:
        for run in sorted(runs):
            namespace, fd = leased[(base, run)]
            reject_tracked(root / base / run)
            owner = record(fd, "owner.json", schema)
            expected = components.expected(repo, root, fd, producer,
                                           owner["upstream_run_id"])
            if owner != expected or owner["run_id"] != run:
                raise p.PolicyError("P4_ASSURANCE_READER_PROVENANCE_CHANGED")
            raw = read_bounded(fd, components.NAME, 4096, private=True)
            if raw != components.payload(owner):
                raise p.PolicyError("P4_ASSURANCE_READER_PAYLOAD_CHANGED")
            rows.append({
                "producer": producer,
                "artifact_class": artifact_class,
                "profile_id": profile,
                "run_id": run,
                "owner_digest": p.digest(owner),
                "source_digest": owner["source_digest"],
                "source_commit": owner["source_commit"],
                "payload_digest": owner["payload_digest"],
                "consumer_id": consumer_id,
            })
            with relative_dir(namespace, run, private=True) as current:
                if identity(current) != identity(fd):
                    raise p.PolicyError("P4_ASSURANCE_READER_PROVENANCE_CHANGED")
    return rows


def assurance_readback(root, runs):
    """Supported sanitized assurance report reader with a descriptor lease."""
    return {"producer": "security-assurance", "consumer_id": ASSURANCE_REPORT_CONSUMER_ID,
            "artifacts": _assurance_component_rows(
                root, runs, consumer_id=ASSURANCE_REPORT_CONSUMER_ID)}


def assurance_compare(root, runs):
    """Compare two exact validation summaries under one durable read window."""
    if len(runs) != 2:
        raise p.PolicyError("P4_ASSURANCE_COMPARE_SCOPE_INVALID")
    rows = _assurance_component_rows(
        root, runs, consumer_id=ASSURANCE_COMPARE_CONSUMER_ID)
    return {"producer": "security-assurance", "consumer_id": ASSURANCE_COMPARE_CONSUMER_ID,
            "before": rows[0], "after": rows[1], "changed": rows[0] != rows[1]}


MAX_PRESERVED = 32
MAX_PRESERVED_METADATA = 256 * 1024


def preserved_artifacts(root, lane, runs, *, consumer_id=PRESERVATION_CONSUMER_ID):
    """Independently observe pre-existing registered payloads and fixed metadata.

    This is a bounded publication preservation observation, not closure of
    arbitrary retained roots, installed environments, or external readers.
    An unsupported/incomplete prior artifact blocks the case.
    """
    definitions = {base: (schema, artifact_class, profile)
                   for base, schema, artifact_class, profile in namespaces_for(lane)}
    if set(runs) != set(definitions):
        raise p.PolicyError("P4_REAL_CASE_PRESERVATION_SCOPE_CHANGED")
    targets = sorted((base, run) for base, items in runs.items() for run in items)
    if len(targets) > MAX_PRESERVED or len(targets) != len(set(targets)):
        raise p.PolicyError("P4_REAL_CASE_PRESERVATION_LIMIT")
    if not targets:
        return []
    rows = []
    with absolute_dir(root) as repo, references.consumer_read_leases(
            repo, targets, consumer_id=consumer_id,
            dependency_root=root if consumer_id is not None else None) as leased:
        for base, run in targets:
            schema, artifact_class, profile = definitions[base]
            namespace, fd = leased[(base, run)]
            reject_tracked(root / base / run)
            if profile == profiles.CACHE:
                import dev_storage_cache_payload as cache
                from dev_storage_cache_authority import namespace_entries
                original, terminal, owner, measured = cache.readback(root, repo, fd, run)
                namespace_entries(fd, original)
                skip = set()
            else:
                if profile == profiles.PACKAGE:
                    from dev_storage_package_authority import observe_package
                    owner = observe_package(root, repo, fd, run)
                    name = "developer-source.tar.gz"
                else:
                    owner = record(fd, "owner.json", schema)
                    name = "report" if profile == profiles.TREE else "summary.json"
                if owner["root_identity"] != p.digest(identity(fd)) or owner["run_id"] != run:
                    raise p.PolicyError("P4_REAL_CASE_PRESERVATION_SCOPE_CHANGED")
                closure = record(fd, references.NAME, "p4-summary-reference-closure")
                if closure != references.expected(owner):
                    raise p.PolicyError("P4_REAL_CASE_PRESERVATION_SCOPE_CHANGED")
                with profiles.scope(profile), open_member(fd, name, directory=profile == profiles.TREE, private=True) as payload:
                    measured = tree.observe(payload, name)
                skip = {name}
            # Bind the observed top-level metadata contents, including any
            # existing holds. Proof environments remain outside this inventory.
            metadata = []
            with os.scandir(fd) as entries:
                names = []
                for entry in entries:
                    if len(names) >= 512:
                        raise p.PolicyError("P4_REAL_CASE_PRESERVATION_LIMIT")
                    names.append(entry.name)
            for name in sorted(names):
                if name in skip:
                    continue
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                import stat
                if stat.S_ISDIR(info.st_mode) and profile == profiles.CACHE:
                    with relative_dir(fd, name, private=True) as child:
                        metadata.append([name, "protected-directory", identity(child)])
                elif stat.S_ISREG(info.st_mode):
                    with open_member(fd, name, private=True) as member:
                        if os.fstat(member).st_size > MAX_PRESERVED_METADATA and name == "sbom.spdx.json" and profile == profiles.PACKAGE:
                            from release_source_sbom import MAX_SBOM
                            limit = MAX_SBOM
                        else:
                            limit = MAX_PRESERVED_METADATA
                        metadata.append([name, "file", identity(member), hash_fd(member, limit, seconds=120)])
                else:
                    raise p.PolicyError("P4_REAL_CASE_PRESERVATION_SCOPE_CHANGED")
            rows.append({"namespace": base, "run_id": run, "root_identity": p.digest(identity(fd)),
                         "digest": p.digest([identity(namespace), owner, measured["fingerprint"], metadata])})
    # Lifecycle preservation envelopes require canonical ordering. Namespace
    # traversal order is stable but is not the canonical order of the complete
    # evidence rows once more than one prior generation is retained.
    return sorted(rows, key=p.canonical)


def observe_delta(root, lane, before, expected_head):
    after = namespace_snapshot(root, lane)
    if set(before) != set(after):
        raise p.PolicyError("P4_REAL_CASE_PUBLICATION_UNCERTAIN")
    runs = []
    for base, _, _, _ in namespaces_for(lane):
        added = after[base] - before[base]
        if len(added) != 1 or not before[base] <= after[base]:
            raise p.PolicyError("P4_REAL_CASE_PUBLICATION_UNCERTAIN")
        runs.append(added.pop())
    return readback(root, lane, runs, expected_head)


def _observer_baseline(root, lane):
    baseline = p.decode(os.environ["POCKETLAB_P4_OBSERVER_BASELINE"].encode())
    expected = {base for base, *_ in namespaces_for(lane)}
    if (not isinstance(baseline, dict) or set(baseline) != {"runs", "preserved"}
            or not isinstance(baseline["runs"], dict) or set(baseline["runs"]) != expected
            or any(not isinstance(rows, list) or len(rows) > MAX_PRESERVED
                   or any(not isinstance(run, str) or not re.fullmatch(r"[a-f0-9]{32}", run) for run in rows)
                   or rows != sorted(set(rows)) for rows in baseline["runs"].values())):
        raise p.PolicyError("P4_CASE_OBSERVER_BASELINE_INVALID")
    return baseline, {key: set(rows) for key, rows in baseline["runs"].items()}


def observer(root, lane, command):
    if (lane not in LANES or root != p.ROOT or sys.platform != "linux"
            or os.environ.get("TERMUX_VERSION")
            or not root.name.startswith("pocketlab-p4-qualification-")
            or root.is_relative_to(Path("/data")) or root.is_relative_to(Path("/mnt"))
            or os.environ.get("POCKETLAB_P4_REAL_CASE") != lane):
        raise p.PolicyError("P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED")
    with absolute_dir(root) as fd:
        require_private(fd)
    if command == "--observe-before":
        before = namespace_snapshot(root, lane)
        return {"runs": {key: sorted(value) for key, value in before.items()},
                "preserved": preserved_artifacts(root, lane, before)}
    if command in {"--observe-after", "--observe-reference"}:
        baseline, runs = _observer_baseline(root, lane)
        if command == "--observe-reference":
            reference_run = os.environ.get("POCKETLAB_P4_REAL_CASE_REFERENCE_RUN")
            if not isinstance(reference_run, str) or not re.fullmatch(r"[a-f0-9]{32}", reference_run):
                raise p.PolicyError("P4_CASE_REFERENCE_RUN_INVALID")
            if any(reference_run not in rows for rows in runs.values()):
                raise p.PolicyError("P4_CASE_REFERENCE_RUN_MISSING")
            if namespace_snapshot(root, lane) != runs:
                raise p.PolicyError("P4_REAL_CASE_PUBLICATION_UNCERTAIN")
            observed = readback(
                root, lane,
                [reference_run for _ in namespaces_for(lane)],
                os.environ["POCKETLAB_P4_EXPECTED_HEAD"])
        else:
            observed = observe_delta(root, lane, runs, os.environ["POCKETLAB_P4_EXPECTED_HEAD"])
        preserved = preserved_artifacts(root, lane, runs)
        if preserved != baseline["preserved"]:
            raise p.PolicyError("P4_REAL_CASE_PROTECTED_ARTIFACT_CHANGED")
        observed["preservation"] = {"before": preserved, "after_digest": p.digest(preserved)}
        return observed
    raise p.PolicyError("P4_CASE_OBSERVER_COMMAND_INVALID")


def controller_baseline(root, head):
    # Fixed source-owned baseline selection: the exact first parent of the
    # independently reviewed candidate, not an arbitrary caller Git ref.
    from dev_storage_package_integrity import _git
    if not re.fullmatch(r"[a-f0-9]{40}", head):
        raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
    result = _git(root, "rev-parse", head + "^1", limit=4096).decode().strip()
    if not re.fullmatch(r"[a-f0-9]{40}", result) or result == head:
        raise p.PolicyError("P4_REAL_CASE_PROVENANCE_CHANGED")
    return result


def qualification_scratch(root):
    """Resolve an optional short, private scratch root for real qualification.

    Chrome and other producer tools can impose pathname limits below the
    length of a valid repository checkout path.  The override is accepted
    only when it is an existing private directory outside the reviewed
    checkout and outside Git ownership; the normal checkout-local path
    remains the default.
    """
    root = Path(root).resolve()
    configured = os.environ.get("POCKETLAB_P4_QUALIFICATION_TMPDIR")
    if not configured:
        return root / ".pocketlab-dev/tmp"
    try:
        scratch = Path(configured)
        if not scratch.is_absolute() or scratch.is_symlink():
            raise p.PolicyError("P4_REAL_CASE_SCRATCH_INVALID")
        scratch = scratch.resolve(strict=True)
        if (not scratch.is_dir() or scratch == root
                or scratch.is_relative_to(root)
                or scratch.is_relative_to(Path("/mnt"))
                or scratch.is_relative_to(Path("/data"))):
            raise p.PolicyError("P4_REAL_CASE_SCRATCH_INVALID")
        with absolute_dir(scratch) as fd:
            require_private(fd)
        reject_tracked(scratch)
        return scratch
    except (OSError, ValueError, p.PolicyError) as exc:
        raise p.PolicyError("P4_REAL_CASE_SCRATCH_INVALID") from exc


def observe(root, lane):
    if (lane not in LANES or root != p.ROOT or sys.platform != "linux"
            or os.environ.get("TERMUX_VERSION")
            or not root.name.startswith("pocketlab-p4-qualification-")
            or root.is_relative_to(Path("/data")) or root.is_relative_to(Path("/mnt"))
            or os.environ.get("POCKETLAB_P4_REAL_CASE") != lane):
        raise p.PolicyError("P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED")
    with absolute_dir(root) as fd:
        require_private(fd)
    preflight(root, os.environ["POCKETLAB_P4_EXPECTED_HEAD"],
              os.environ["POCKETLAB_P4_EXPECTED_BRANCH"],
              expected_tree=os.environ["POCKETLAB_P4_EXPECTED_TREE"],
              expected_workspace=os.environ["POCKETLAB_P4_EXPECTED_WORKSPACE"],
              expected_contracts=os.environ["POCKETLAB_P4_EXPECTED_CONTRACTS"])
    ensure_private_state_root(root)
    producer = LANES[lane]
    if lane in {"cache-github", "cache-pypi"}:
        from dev_storage_cache_generation import INTENT
        tool = "syft" if lane == "cache-github" else "semgrep"
        command = [sys.executable, "scripts/dev/lite/dev_storage_cache_generation.py",
                   "--tool-id", tool, "--intent", INTENT + tool]
    elif lane == "package":
        command = [sys.executable, "scripts/dev/lite/dev_storage_package_producer.py",
                   "--intent", "create:managed-developer-source-package"]
    elif lane == "controller":
        command = [sys.executable, "scripts/dev/lite/dev_storage_controller_case.py"]
    elif lane == "runtime":
        command = [sys.executable, "scripts/dev/lite/run-coordinated-runtime-qualification.py",
                   "--candidate-sha", os.environ["POCKETLAB_P4_EXPECTED_HEAD"], "--keep-root",
                   "--evidence-dir", str(root / ".pocketlab-dev/validation" / ("p4-runtime-" + uuid.uuid4().hex))]
    elif lane == "validation":
        command = [sys.executable, "scripts/dev/lite/validation_evidence.py", "run",
                   "--name", "p4-qualification-" + uuid.uuid4().hex,
                   "--", sys.executable, "-c", "print('isolated P4 validation fixture')"]
    else:
        command = [sys.executable, "scripts/dev/lite/dev_storage_browser.py" if lane == "browser"
                   else "scripts/dev/lite/run-docs-tests.py"]
    before = namespace_snapshot(root, lane)
    # The collector supplies an allowlisted environment; do not reuse a
    # running docs server and never route mocked browser tests to a live URL.
    env = os.environ.copy()
    env.update(CI="1", POCKETLAB_DEV_TMPDIR=str(qualification_scratch(root)),
               POCKETLAB_DEV_PYTHON=sys.executable)
    for key in ("POCKETLAB_SKIP_DOCS_WEB_SERVER", "LITE_DOCS_URL", "LITE_BASE_URL",
                "POCKETLAB_HARNESS_BROWSER_BRIDGE", "LITE_QUALIFICATION_BROWSER_BRIDGE"):
        env.pop(key, None)
    result = subprocess.run(command, cwd=root, env=env, check=False, timeout=1500)
    if result.returncode:
        raise p.PolicyError("P4_REAL_CASE_PRODUCER_FAILED")
    observation = observe_delta(root, lane, before, os.environ["POCKETLAB_P4_EXPECTED_HEAD"])
    return {**observation, "qualification_granted": False, "execution_authorization": False}


def main():
    try:
        if len(sys.argv) == 3 and sys.argv[1] in {
                "--observe-before", "--observe-after", "--observe-reference"}:
            value = observer(p.ROOT, sys.argv[2], sys.argv[1])
        elif len(sys.argv) == 2:
            value = observe(p.ROOT, sys.argv[1])
        else:
            raise p.PolicyError("P4_REAL_CASE_SELECTOR_REQUIRED")
        print(p.canonical(value).decode())
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
        print("P4 real producer observation blocked:", reason(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
