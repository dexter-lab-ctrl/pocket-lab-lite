"""P3 execution admission for the invocation-owned synthetic producer only.

Existing P2 adapters deliberately lack complete ownership/reference/coordination
authority. Never translate their facts into executable paths. The qualification
producer emits only deterministic non-sensitive bytes inside a newly owned
isolated workspace. It is not an import interface for historical artifacts.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import hashlib
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import uuid

import dev_storage_adapters as a
import dev_storage_archive as archive
import dev_storage_policy as p
from dev_storage_fs import (absolute_dir, hash_fd, identity, open_member, relative_dir,
                            rename_noreplace, require_private, same_mount, stat_key)
from dev_storage_planning import MUTATIONS, admit_plan, check_id, make_plan, now_utc
from dev_storage_receipts import (DOMAIN, Store, atomic_bytes, atomic_record, exists,
                                  lock, open_store, reason, record)

PRODUCER = "p3-qualification-fixture"
MARKER = "qualification.json"
RUN_RE = re.compile(r"[a-f0-9]{32}")
FIXTURE_VERSION = "pocketlab-lite.dev-storage-qualification-fixture/v1"
EFFECTS = {"archive": "archive_published", "quarantine": "quarantine_published",
           "retire": "source_retired", "restore": "restore_published"}


def run_id(value):
    if not isinstance(value, str) or not RUN_RE.fullmatch(value):
        raise p.PolicyError("P3_FIXTURE_ID_INVALID")
    return value


def payload_for(run):
    return ("Pocket Lab Lite P3 synthetic lifecycle qualification\n" + run_id(run) + "\n").encode("ascii")


def workspace_identity(root, fd):
    return p.digest([str(root), identity(fd)])


def reject_tracked(path):
    """Check exact Git ownership, including an enclosing checkout, without globbing."""
    path = Path(path)
    probe = path if path.is_dir() else path.parent
    # A missing leaf is checked against its nearest existing ancestor.
    while not probe.exists():
        probe = probe.parent
    # Do not trust Git environment overrides in an admission decision.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    # If no ancestor has a .git marker this is an isolated non-Git workspace.
    if not any(os.path.lexists(parent / ".git") for parent in (probe, *probe.parents)):
        return
    try:
        result = subprocess.run(["git", "-C", str(probe), "rev-parse", "--show-toplevel"],
                                env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=5, check=False)
        if result.returncode or len(result.stdout) > 4096:
            raise p.PolicyError("P3_GIT_AUTHORITY_UNAVAILABLE")
        top = Path(os.fsdecode(result.stdout.rstrip(b"\n")))
        if not path.is_relative_to(top) or path == top or ".git" in path.relative_to(top).parts:
            raise p.PolicyError("P3_TRACKED_OR_GIT_ROOT")
        query = subprocess.run(["git", "--literal-pathspecs", "-C", str(top), "ls-files",
                                "--cached", "--error-unmatch", "--", str(path.relative_to(top))],
                               env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=5, check=False)
        if query.returncode == 0:
            raise p.PolicyError("P3_TRACKED_SOURCE")
        if query.returncode != 1:
            raise p.PolicyError("P3_GIT_AUTHORITY_UNAVAILABLE")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise p.PolicyError("P3_GIT_AUTHORITY_UNAVAILABLE") from exc


def initialize_qualification(root, *, at):
    """Test harness API: allocate a fresh private workspace and known payload.

    No public import/registration command, no real repository marker creation,
    no existing-directory adoption, and no arbitrary input bytes.
    """
    root = Path(root)
    p.instant(at)
    if not root.is_absolute() or root.name in {"", ".", "..", ".git", ".pocketlab-dev"}:
        raise p.PolicyError("P3_FIXTURE_ROOT_INVALID")
    with absolute_dir(root.parent) as parent:
        require_private(parent)
        reject_tracked(root)
        os.mkdir(root.name, 0o700, dir_fd=parent)
        os.fsync(parent)
        with open_member(parent, root.name, directory=True, private=True) as repo:
            if archive.mount_details(repo)["filesystem"] not in archive.LOCAL_DURABLE_FS:
                raise p.PolicyError("P3_LOCAL_PROVIDER_UNSUPPORTED")
            with relative_dir(repo, DOMAIN, create=True, private=True) as domain:
                marker = {"schema_version": FIXTURE_VERSION, "workspace": workspace_identity(root, repo),
                          "nonce": uuid.uuid4().hex}
                atomic_record(domain, MARKER, marker)
                atomic_bytes(domain, "approval-key", secrets.token_bytes(32), limit=32)
                for name in ("fixtures", "quarantine", "restores", "approvals", "operations"):
                    os.mkdir(name, 0o700, dir_fd=domain)
                os.fsync(domain)
                run = uuid.uuid4().hex
                with relative_dir(domain, "fixtures", private=True) as fixtures:
                    os.mkdir(run, 0o700, dir_fd=fixtures)
                    os.fsync(fixtures)
                    with relative_dir(fixtures, run, private=True) as owned:
                        data = payload_for(run)
                        owner = {"schema_version": FIXTURE_VERSION, "run_id": run,
                                 "created_at": p.utc(at), "workspace": marker["workspace"],
                                 "nonce": marker["nonce"], "payload_digest": hashlib.sha256(data).hexdigest()}
                        atomic_bytes(owned, archive.MEMBER, data)
                        atomic_record(owned, "owner.json", owner)
    return run


class Manager:
    def __init__(self, root, *, archive_root=None, provider="local", clock=now_utc):
        self.root = Path(root)
        self.archive_root = Path(archive_root) if archive_root else None
        self.provider = provider
        self.clock = clock

    def _authority(self, store):
        require_private(store.root)
        store.stable()
        if exists(store.root, ".git"):
            raise p.PolicyError("P3_REAL_PRODUCER_AUTHORITY_REQUIRED")
        with absolute_dir(self.root) as current:
            if identity(current) != identity(store.root):
                raise p.PolicyError("P3_WORKSPACE_CHANGED")
        marker = record(store.domain, MARKER)
        if (set(marker) != {"schema_version", "workspace", "nonce"}
                or marker["schema_version"] != FIXTURE_VERSION
                or marker["workspace"] != workspace_identity(self.root, store.root)
                or not isinstance(marker["nonce"], str) or not RUN_RE.fullmatch(marker["nonce"])):
            raise p.PolicyError("P3_QUALIFICATION_PROVENANCE_INVALID")
        reject_tracked(self.root / DOMAIN)
        return marker

    def _owner(self, store, run):
        run_id(run)
        marker = self._authority(store)
        with store.directory("fixtures/" + run) as fd:
            owner = record(fd, "owner.json")
        expected = hashlib.sha256(payload_for(run)).hexdigest()
        if (set(owner) != {"schema_version", "run_id", "created_at", "workspace", "nonce", "payload_digest"}
                or owner["schema_version"] != FIXTURE_VERSION or owner["run_id"] != run
                or owner["workspace"] != marker["workspace"] or owner["nonce"] != marker["nonce"]
                or owner["payload_digest"] != expected):
            raise p.PolicyError("P3_FIXTURE_PROVENANCE_INVALID")
        p.instant(owner["created_at"])
        return owner

    def _known_member(self, owner):
        return {"name": archive.MEMBER, "size": len(payload_for(owner["run_id"])),
                "sha256": owner["payload_digest"]}

    def _source(self, stack, store, owner, *, quarantine=False, allow_absent=False):
        run = owner["run_id"]
        relative = ("quarantine/" + run + ".payload" if quarantine
                    else "fixtures/" + run + "/" + archive.MEMBER)
        parent, name = relative.rsplit("/", 1)
        fd = stack.enter_context(store.directory(parent))
        path = DOMAIN + "/" + relative
        if not exists(fd, name):
            if allow_absent:
                return {"parent": fd, "name": name, "path": path, "fd": None,
                        "fingerprint": None, "allocated": None}
            raise p.PolicyError("P3_SOURCE_ABSENT")
        member = stack.enter_context(open_member(fd, name, private=True))
        info = os.fstat(member)
        expected = self._known_member(owner)
        if info.st_size != expected["size"] or hash_fd(member) != expected["sha256"]:
            raise p.PolicyError("P3_FIXTURE_PAYLOAD_CHANGED")
        return {"parent": fd, "name": name, "path": path, "fd": member,
                "fingerprint": p.digest([p.digest(owner), path, identity(member), stat_key(info), expected]),
                "allocated": info.st_blocks * 512}

    def _source_stable(self, store, owner, source):
        self._authority(store)
        if self._owner(store, owner["run_id"]) != owner:
            raise p.PolicyError("P3_FIXTURE_PROVENANCE_CHANGED")
        relative_parent = source["path"].removeprefix(DOMAIN + "/").rsplit("/", 1)[0]
        with store.directory(relative_parent) as current_parent:
            if identity(current_parent) != identity(source["parent"]):
                raise p.PolicyError("P3_SOURCE_PARENT_CHANGED")
        if source["fd"] is None:
            if exists(source["parent"], source["name"]):
                raise p.PolicyError("P3_SOURCE_CHANGED")
            return
        fd = source["fd"]
        expected = self._known_member(owner)
        with open_member(source["parent"], source["name"], private=True) as current:
            if (identity(current) != identity(fd) or hash_fd(current) != expected["sha256"]
                    or p.digest([p.digest(owner), source["path"], identity(current),
                                 stat_key(os.fstat(current)), expected]) != source["fingerprint"]):
                raise p.PolicyError("P3_SOURCE_CHANGED")

    def _unresolved(self, store, run, *, exclude=None):
        for oid in store.operation_ids():
            if oid == exclude:
                continue
            # Unknown/corrupt evidence is not safe to ignore.
            _, previous = store.load_approval(oid)
            if previous["producer_run_id"] != run:
                continue
            receipt = store.read_receipt(oid)
            if receipt is None or receipt["recovery_required"]:
                raise p.PolicyError("P3_UNRESOLVED_OPERATION")

    def _reference(self, store, ref, run, allowed):
        check_id(ref)
        receipt = store.read_receipt(ref)
        _, plan = store.load_approval(ref)
        if (receipt is None or receipt["outcome"] != "completed" or receipt["verification"] != "verified"
                or receipt["recovery_required"] or receipt["action"] not in allowed
                or receipt["effects"] != [EFFECTS[receipt["action"]]]
                or plan["producer_id"] != PRODUCER or plan["producer_run_id"] != run):
            raise p.PolicyError("P3_REFERENCE_NOT_VERIFIED")
        return receipt, plan

    def _archive_reference(self, stack, store, owner, ref, *, mutate):
        receipt, previous = self._reference(store, ref, owner["run_id"], {"archive"})
        if not receipt["archive_digest"]:
            raise p.PolicyError("P3_ARCHIVE_REFERENCE_MISSING")
        fd, dest_id = self._provider(stack, mutate=mutate)
        if previous["destination"] != {"provider": "local", "identity": dest_id, "reference": None}:
            raise p.PolicyError("P3_DESTINATION_CHANGED")
        manifest = archive.verify_bundle(fd, archive.bundle_name(ref), plan=previous,
                    expected_member=self._known_member(owner), expected_archive_digest=receipt["archive_digest"])
        return {"fd": fd, "identity": dest_id, "plan": previous, "receipt": receipt, "manifest": manifest}

    def _provider(self, stack, *, mutate):
        if self.provider != "local":
            raise p.PolicyError("P3_NAS_AUTHORIZATION_BLOCKED")
        fd, dest_id = stack.enter_context(archive.local_provider(self.archive_root, self.root))
        reject_tracked(self.archive_root)
        if mutate:
            stack.enter_context(lock(fd))
            archive.provider_stable(fd, self.archive_root, dest_id)
        return fd, dest_id

    def _policy(self, owner, source, at):
        config = p.load_json(p.CONTRACT / "policy.json")
        registry = p.load_json(p.CONTRACT / "producer-registry.json")
        # Only code-generated, isolated qualification payloads enter this lane.
        # No provided facts, arbitrary manifest paths or P2 flags are trusted.
        row = a.facts_row(PRODUCER, owner["run_id"], source["path"], "regenerable_scratch",
                          at, schema="1", source=p.digest(owner), state="completed",
                          outcome="success", original="completed",
                          existence="present" if source["fd"] is not None else "absent",
                          ownership="verified", containment="verified", sensitivity="routine",
                          anchor=owner["created_at"], evidence=[p.digest(owner)],
                          signals=dict.fromkeys(p.SIGNAL_REASONS, False))
        row.update(reference_complete=True, regeneration_verified=True, storage_tier="local_working")
        if source["fd"] is not None:
            row["measurement"].update(apparent_bytes=self._known_member(owner)["size"],
                allocated_bytes=source["allocated"], measured_scope="exact", measurement_status="current",
                allocation_identity=p.digest(identity(source["fd"])), disjoint=True, reason=None)
        facts = {"schema_version": "pocketlab-lite.dev-storage-facts/v1", "artifacts": [row],
                 "references": [], "capacity": {"physical_host": None, "guest": None, "nas": None},
                 "inventory_complete": False, "operation": {"kind": "routine", "estimated_peak_bytes": None}}
        report = p.evaluate(config, registry, facts, at)
        decision = report["decisions"][0]
        if (report["execution_authorization"] is not False or decision["execution_authorization"] is not False):
            raise p.PolicyError("P3_P2_INVARIANT")
        # Remove only volatile observation time and age-in-days. Due/disposition,
        # protection, reference evidence, allocation and all reasons stay bound.
        material = {**decision, "measurement": {k: v for k, v in decision["measurement"].items() if k != "observed_at"},
                    "retention": {k: v for k, v in decision["retention"].items() if k != "age_days"}}
        return config, registry, report, decision, p.digest(material)

    def _prepare(self, stack, store, run, action, reference, *, at, created_at, mutate=False, exclude=None):
        if action not in MUTATIONS:
            raise p.PolicyError("P3_ACTION_UNSUPPORTED")
        owner = self._owner(store, run)
        self._unresolved(store, run, exclude=exclude)
        reasons = []
        # Retirement always acts on the previously quarantined exact file;
        # restore does not overwrite the original or restart a producer.
        source = self._source(stack, store, owner, quarantine=(action == "retire"),
                              allow_absent=(action == "restore"))
        config, registry, report, decision, decision_digest = self._policy(owner, source, at)
        candidate = (decision["protection"] == "disposable_candidate"
                     and decision["advisory_action"] == "potential_disposal_review")
        if action == "restore" and source["fd"] is None:
            # Absence is not disposal permission. For restoration only, an
            # independently verified P3 lineage can explain absent original
            # bytes. All other P2 protection remains mandatory.
            candidate = (decision["protection"] == "retain"
                         and decision["retention"]["review_due"] is True
                         and set(decision["reason_codes"]) <= {"ARTIFACT_ALREADY_ABSENT", "RETENTION_REVIEW_DUE"})
        if not candidate:
            reasons.extend(decision["reason_codes"])
            reasons.append("P3_P2_REVIEW_NOT_ELIGIBLE")
        source_identity = p.digest(owner)
        source_fingerprint = source["fingerprint"]
        dest, dest_fd, archive_ref = None, None, None
        member = self._known_member(owner)
        peak = member["size"] + 1024 * 1024
        if action == "archive":
            if reference is not None:
                raise p.PolicyError("P3_REFERENCE_UNEXPECTED")
            dest_fd, dest_id = self._provider(stack, mutate=mutate)
            dest = {"provider": "local", "identity": dest_id, "reference": None}
        elif action == "quarantine":
            if reference is not None:
                raise p.PolicyError("P3_REFERENCE_UNEXPECTED")
            dest_fd = stack.enter_context(store.directory("quarantine"))
            same_mount(dest_fd, source["parent"])
            dest = {"provider": "quarantine", "identity": p.digest(identity(dest_fd)), "reference": None}
            if exists(dest_fd, run + ".payload"):
                reasons.append("P3_DESTINATION_CONFLICT")
        elif action == "retire":
            if not reference:
                raise p.PolicyError("P3_ARCHIVE_REFERENCE_REQUIRED")
            archive_ref = self._archive_reference(stack, store, owner, reference, mutate=mutate)
            # Require exactly one completed quarantine matching the live inode
            # and bytes. A mere file in quarantine is not provenance.
            lineage = []
            for oid in store.operation_ids():
                receipt = store.read_receipt(oid)
                if receipt and receipt["action"] == "quarantine" and receipt["outcome"] == "completed":
                    _, previous = store.load_approval(oid)
                    if (previous["producer_run_id"] == run and receipt["source_after"] == source_fingerprint
                            and receipt["source_before"] == archive_ref["plan"]["source"]["fingerprint"]):
                        lineage.append(oid)
            if len(lineage) != 1:
                raise p.PolicyError("P3_QUARANTINE_REFERENCE_REQUIRED")
            source_identity = p.digest([source_identity, lineage[0], p.digest(archive_ref["receipt"])])
            dest = {"provider": "local", "identity": archive_ref["identity"], "reference": reference}
        elif action == "restore":
            if not reference:
                raise p.PolicyError("P3_RESTORE_REFERENCE_REQUIRED")
            receipt, prior = self._reference(store, reference, run, {"archive", "quarantine"})
            if prior["action"] == "archive":
                archive_ref = self._archive_reference(stack, store, owner, reference, mutate=mutate)
                restore_fingerprint = p.digest([archive_ref["identity"], archive_ref["manifest"], receipt])
            else:
                quarantined = self._source(stack, store, owner, quarantine=True)
                if quarantined["fingerprint"] != receipt["source_after"]:
                    raise p.PolicyError("P3_QUARANTINE_CHANGED")
                restore_fingerprint = quarantined["fingerprint"]
                archive_ref = {"quarantined": quarantined, "receipt": receipt, "plan": prior}
            if source["fd"] is None:
                # Absence must be explained by an immutable completed move or
                # retirement, not merely by a missing path.
                lineage = []
                for oid in store.operation_ids():
                    if oid == exclude:
                        continue
                    prior_receipt = store.read_receipt(oid)
                    if not prior_receipt or prior_receipt["outcome"] != "completed":
                        continue
                    _, prior_plan = store.load_approval(oid)
                    if prior_plan["producer_run_id"] == run and prior_receipt["action"] in {"quarantine", "retire"}:
                        lineage.append(oid)
                if not lineage:
                    raise p.PolicyError("P3_ABSENCE_LINEAGE_REQUIRED")
                source_identity = p.digest([source_identity, sorted(lineage)])
            source_identity = p.digest([source_identity, p.digest(receipt), source_fingerprint])
            source_fingerprint = restore_fingerprint
            dest_fd = stack.enter_context(store.directory("restores"))
            dest = {"provider": "restore", "identity": p.digest(identity(dest_fd)), "reference": reference}
            if exists(dest_fd, run + ".payload"):
                reasons.append("P3_DESTINATION_CONFLICT")
        if mutate and action in {"archive", "restore"}:
            archive.require_capacity(dest_fd, peak, config)
        # Source fingerprints and destination identity bind the exact plan;
        # the immutable P2 material projection is separately re-evaluated.
        plan = make_plan(artifact=decision, source={"identity": source_identity, "fingerprint": source_fingerprint},
            metadata=[DOMAIN + "/fixtures/" + run + "/owner.json"],
            observation_id=p.digest([source_identity, source_fingerprint, decision_digest, dest]),
            policy_digest=report["policy_digest"], registry_digest=p.digest(registry),
            decision_digest=decision_digest, action=action, destination=dest, created_at=created_at,
            reasons=reasons, estimate={"current_allocation": source["allocated"],
                "candidate_allocation": source["allocated"] if candidate else None,
                "archive_bytes": None, "temporary_bytes": peak if action in {"archive", "restore"} else None,
                "retirement_effect": None, "guaranteed_savings": None})
        return plan, {"owner": owner, "source": source, "destination_fd": dest_fd,
                      "archive_reference": archive_ref, "member": member, "config": config}

    def fixture_inventory(self, run, *, at=None, location="original"):
        at = at or self.clock()
        with open_store(self.root) as store, ExitStack() as stack:
            owner = self._owner(store, run)
            if location not in {"original", "quarantine"}:
                raise p.PolicyError("P3_LOCATION_INVALID")
            source = self._source(stack, store, owner, quarantine=location == "quarantine", allow_absent=True)
            _, registry, report, decision, material = self._policy(owner, source, at)
            result = {"schema_version": "pocketlab-lite.dev-storage-inventory/v1",
                    "observation_id": p.digest([p.digest(owner), source["fingerprint"], material]),
                    "observed_at": p.utc(at), "selected_metadata": [DOMAIN + "/fixtures/" + run + "/owner.json"],
                    "scope_notes": ["P3_SYNTHETIC_QUALIFICATION_ONLY"], "inventory_complete": False,
                    "registry_digest": p.digest(registry), "policy_digest": report["policy_digest"],
                    "decision_digest": p.digest(report), "decision": report, "measurements": {},
                    "execution_authorization": False}
            p.validate_schema("p3-inventory", result)
            return result

    def plan(self, run, action, *, reference=None, at=None, artifact_id=None):
        at = at or self.clock()
        with open_store(self.root) as store, ExitStack() as stack:
            plan, _ = self._prepare(stack, store, run, action, reference, at=at, created_at=at)
            if artifact_id is not None and check_id(artifact_id) != plan["artifact_id"]:
                raise p.PolicyError("P3_ARTIFACT_NOT_SELECTED")
            return plan

    def _readmit(self, stack, store, plan, *, at, mutate=False):
        self._authority(store)
        admit_plan(plan, at=at, expected=plan["plan_id"])
        if plan["producer_id"] != PRODUCER or plan["action"] not in MUTATIONS or plan["reasons"]:
            raise p.PolicyError("P3_PLAN_BLOCKED")
        reference = plan["destination"]["reference"] if plan["destination"] else None
        current, context = self._prepare(stack, store, plan["producer_run_id"], plan["action"], reference,
                       at=at, created_at=plan["created_at"], mutate=mutate, exclude=plan["plan_id"])
        if current != plan:
            raise p.PolicyError("P3_REVALIDATION_CHANGED")
        if plan["action"] == "archive":
            fd = context["destination_fd"]
            if exists(fd, archive.bundle_name(plan["plan_id"])) or exists(fd, ".partial-" + plan["plan_id"]):
                raise p.PolicyError("P3_DESTINATION_CONFLICT")
        return context

    def approve(self, plan, *, digest, intent):
        at = self.clock()
        admit_plan(plan, at=at, expected=digest)
        if plan["producer_id"] != PRODUCER or plan["reasons"] or plan["action"] not in MUTATIONS:
            raise p.PolicyError("P3_PLAN_BLOCKED")
        with open_store(self.root) as store, lock(store.domain), ExitStack() as stack:
            self._readmit(stack, store, plan, at=at)
            return store.issue_approval(plan, at, intent)

    def _effect(self, store, plan, context, *, at):
        action, oid, run = plan["action"], plan["plan_id"], plan["producer_run_id"]
        owner, source, dest = context["owner"], context["source"], context["destination_fd"]
        reference, member = context["archive_reference"], context["member"]

        def stable():
            self._source_stable(store, owner, source)
            if action == "archive":
                archive.provider_stable(dest, self.archive_root, plan["destination"]["identity"])
            elif reference and "fd" in reference:
                archive.provider_stable(reference["fd"], self.archive_root, reference["identity"])
            elif reference and "quarantined" in reference:
                self._source_stable(store, owner, reference["quarantined"])
            if dest is not None and action in {"quarantine", "restore"}:
                with store.directory("quarantine" if action == "quarantine" else "restores") as check:
                    if identity(check) != identity(dest) or p.digest(identity(dest)) != plan["destination"]["identity"]:
                        raise p.PolicyError("P3_DESTINATION_CHANGED")

        stable()
        if action == "archive":
            manifest = archive.publish(dest, source["fd"], plan=plan, member=member, at=at, revalidate=stable)
            return source["fingerprint"], manifest["archive_digest"]
        if action == "quarantine":
            target = run + ".payload"
            same_mount(source["parent"], dest)
            reject_tracked(self.root / DOMAIN / "quarantine" / target)
            stable()
            rename_noreplace(source["parent"], source["name"], dest, target)
            os.fsync(source["parent"])
            os.fsync(dest)
            if exists(source["parent"], source["name"]):
                raise p.PolicyError("P3_SOURCE_REAPPEARED")
            with ExitStack() as stack:
                after = self._source(stack, store, owner, quarantine=True)
                if identity(after["fd"]) != identity(source["fd"]):
                    raise p.PolicyError("P3_QUARANTINE_CHANGED")
                return after["fingerprint"], None
        if action == "retire":
            # Archive integrity is checked again after locking and immediately
            # before the sole irreversible unlink. No directory recursion.
            archive.verify_bundle(reference["fd"], archive.bundle_name(plan["destination"]["reference"]),
                plan=reference["plan"], expected_member=member,
                expected_archive_digest=reference["receipt"]["archive_digest"])
            reject_tracked(self.root / source["path"])
            stable()
            os.unlink(source["name"], dir_fd=source["parent"])
            os.fsync(source["parent"])
            if exists(source["parent"], source["name"]):
                raise p.PolicyError("P3_RETIREMENT_UNCERTAIN")
            return None, reference["receipt"]["archive_digest"]
        if action == "restore":
            target, staging = run + ".payload", ".partial-" + oid
            if exists(dest, target) or exists(dest, staging):
                raise p.PolicyError("P3_DESTINATION_CONFLICT")
            reject_tracked(self.root / DOMAIN / "restores" / target)
            stable()
            out = os.open(staging, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dest)
            try:
                if "fd" in reference:
                    archive.verify_bundle(reference["fd"], archive.bundle_name(plan["destination"]["reference"]),
                        plan=reference["plan"], expected_member=member,
                        expected_archive_digest=reference["receipt"]["archive_digest"], restore_fd=out)
                else:
                    quarantined = reference["quarantined"]
                    self._source_stable(store, owner, quarantined)
                    data = os.read(quarantined["fd"], member["size"] + 1)
                    if len(data) != member["size"] or os.write(out, data) != len(data):
                        raise p.PolicyError("P3_RESTORE_WRITE_FAILED")
                    self._source_stable(store, owner, quarantined)
                os.fsync(out)
                if hash_fd(out) != member["sha256"]:
                    raise p.PolicyError("P3_RESTORE_VERIFICATION_FAILED")
                stable()
                rename_noreplace(dest, staging, dest, target)
                os.fsync(dest)
                with open_member(dest, target, private=True) as published:
                    if identity(out) != identity(published) or hash_fd(published) != member["sha256"]:
                        raise p.PolicyError("P3_RESTORE_VERIFICATION_FAILED")
                    return p.digest([identity(published), stat_key(os.fstat(published)), member]), (
                        reference["receipt"]["archive_digest"] if "fd" in reference else None)
            finally:
                os.close(out)
        raise p.PolicyError("P3_ACTION_UNSUPPORTED")

    def preview(self, plan, *, digest):
        at = self.clock()
        admit_plan(plan, at=at, expected=digest)
        if plan["reasons"]:
            return {"plan_id": plan["plan_id"], "status": "blocked", "reason_codes": plan["reasons"],
                    "execution_authorization": False}
        with open_store(self.root) as store, ExitStack() as stack:
            self._readmit(stack, store, plan, at=at)
        return {"plan_id": plan["plan_id"], "status": "review_only", "execution_authorization": False,
                "approval_required": True}

    def apply(self, plan, *, digest, approval_id):
        check_id(approval_id)
        admit_plan(plan, expected=digest)
        if plan["producer_id"] != PRODUCER or plan["reasons"] or plan["action"] not in MUTATIONS:
            raise p.PolicyError("P3_PLAN_BLOCKED")
        oid = plan["plan_id"]
        with open_store(self.root) as store, lock(store.domain):
            self._authority(store)
            approval, approved_plan = store.load_approval(oid, approval_id=approval_id)
            if approved_plan != plan:
                raise p.PolicyError("P3_APPROVAL_BINDING_INVALID")
            if store.operation_exists(oid):
                receipt = store.read_receipt(oid)
                if receipt is not None:
                    return receipt  # immutable outcome; no repeat mutation
                return {"operation_id": oid, "outcome": "recovery_required",
                        "reason_codes": ["P3_FINAL_RECEIPT_MISSING"], "recovery_required": True}
            at = self.clock()
            store.load_approval(oid, at=at, approval_id=approval_id)
            with store.operation(oid, create=True) as journal:
                store.state(journal, plan, approval, "approved", at)
                store.state(journal, plan, approval, "revalidating", at)
                executing, effects, after, archive_digest = False, [], None, None
                before = plan["source"]["fingerprint"]
                try:
                    with ExitStack() as stack:
                        context = self._readmit(stack, store, plan, at=self.clock(), mutate=True)
                        # Re-admit again after all resource/destination locks.
                        store.load_approval(oid, at=self.clock(), approval_id=approval_id)
                        store.state(journal, plan, approval, "executing", self.clock())
                        executing = True
                        after, archive_digest = self._effect(store, plan, context, at=self.clock())
                        effects = [EFFECTS[plan["action"]]]
                        stage = {"archive": "archive_verified", "quarantine": "quarantined"}.get(plan["action"], "completed")
                        store.state(journal, plan, approval, stage, self.clock(), effects=effects)
                        return store.receipt(journal, plan, approval, "completed", self.clock(),
                            effects=effects, before=before, after=after, archive_digest=archive_digest, verified=True)
                except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt) as exc:
                    code = reason(exc)
                    outcome = ("interrupted" if isinstance(exc, KeyboardInterrupt) else "recovery_required") if executing else "blocked"
                    try:
                        store.state(journal, plan, approval, outcome, self.clock(), effects=effects, reasons=[code])
                        return store.receipt(journal, plan, approval, outcome, self.clock(), effects=effects,
                            reasons=[code], before=before, after=after, archive_digest=archive_digest)
                    except (OSError, p.PolicyError, ValueError, KeyError, TypeError, KeyboardInterrupt):
                        return {"operation_id": oid, "outcome": "recovery_required",
                                "reason_codes": ["P3_RECEIPT_PUBLICATION_UNCERTAIN", code],
                                "effects": effects, "recovery_required": True}

    def history(self, **kwargs):
        try:
            with open_store(self.root) as store:
                return store.history(**kwargs)
        except FileNotFoundError:
            return {"records": [], "next_cursor": None, "ordering": "operation_id_ascending",
                    "execution_authorization": False}

    def reconcile(self, operation_id):
        oid = check_id(operation_id)
        with open_store(self.root) as store:
            approval, plan = store.load_approval(oid)
            evidence_uncertain = False
            try:
                receipt = store.read_receipt(oid)
                states = store.journal(oid)
            except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                receipt, states, evidence_uncertain = None, [], True
            run = run_id(plan["producer_run_id"])
            observed = {}
            owner = self._owner(store, run)
            member = self._known_member(owner)
            def presence(fd, name, *, payload=False):
                try:
                    if not exists(fd, name):
                        return "absent"
                    if payload:
                        with open_member(fd, name, private=True) as member_fd:
                            return "verified-present" if hash_fd(member_fd) == member["sha256"] else "unknown"
                    return "present"
                except (OSError, p.PolicyError):
                    return "unknown"
            for key, directory, name in (
                ("original", "fixtures/" + run, archive.MEMBER),
                ("quarantine", "quarantine", run + ".payload"),
                ("restore", "restores", run + ".payload"),
                ("restore_partial", "restores", ".partial-" + oid)):
                try:
                    with store.directory(directory) as fd:
                        observed[key] = presence(fd, name, payload=key != "restore_partial")
                except (OSError, p.PolicyError):
                    observed[key] = "unknown"
            if plan["action"] in {"archive", "retire", "restore"} and self.archive_root:
                reference = oid if plan["action"] == "archive" else plan["destination"]["reference"]
                if reference:
                    try:
                        with archive.local_provider(self.archive_root, self.root) as (fd, dest_id):
                            observed["archive"] = presence(fd, archive.bundle_name(reference))
                            observed["archive_partial"] = presence(fd, ".partial-" + reference)
                            expected_plan = plan if plan["action"] == "archive" else store.load_approval(reference)[1]
                            if expected_plan["action"] == "archive" and observed["archive"] == "present":
                                owner = self._owner(store, run)
                                if expected_plan["destination"]["identity"] != dest_id:
                                    raise p.PolicyError("P3_DESTINATION_CHANGED")
                                prior = receipt if plan["action"] == "archive" else store.read_receipt(reference)
                                archive.verify_bundle(fd, archive.bundle_name(reference), plan=expected_plan,
                                    expected_member=self._known_member(owner),
                                    expected_archive_digest=prior["archive_digest"] if prior else None)
                                observed["archive_verification"] = ("verified" if prior and prior["archive_digest"]
                                                                    else "verified_without_final_receipt")
                    except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
                        observed["archive_verification"] = "unknown"
            # Presence is not completion. Do not claim rollback, remove partials,
            # write evidence, or repeat an irreversible action during reconciliation.
            return {"operation_id": oid, "plan": plan, "approval": approval,
                    "journal": states, "receipt": receipt, "observed": observed,
                    "outcome": receipt["outcome"] if receipt else "recovery_required",
                    "recovery_required": receipt is None or receipt["recovery_required"],
                    "evidence_uncertain": evidence_uncertain,
                    "recovery_actions": ["owner_review", "preserve_partial_evidence", "fresh_authorization_required"],
                    "execution_authorization": False}
