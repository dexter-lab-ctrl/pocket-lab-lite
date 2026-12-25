"""R03 dry-run owner adapter. Read-only replay; never builds, signs or releases."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re

import dev_storage_policy as p
from dev_storage_authority import workspace_identity
from dev_storage_fs import absolute_dir, relative_dir, identity, require_private, read_bounded, open_member, hash_fd, stat_key
from dev_storage_receipts import record, atomic_record, lock, exists
from dev_storage_p5_recovery import binding_digest, release_version, wrapper_active, wrapper_authorized
from dev_storage_artifact_recovery import require_unambiguous_publication

BASE = ".pocketlab-dev/releases"
OWNER = "p5-r03-release-owner.json"
READY = "p5-recovery-ready.json"
OWNER_TERMINAL = "p5-owner-terminal.json"
MAX_ASSET = 2 * 1024**3


def custody(fd):
    info = os.fstat(fd)
    if info.st_uid != os.geteuid() or info.st_mode & 0o022:
        raise p.PolicyError("P5_R03_RELEASE_CUSTODY_UNPROVEN")


class ReleaseOwner:
    READY = READY

    def __init__(self, root):
        self.root = Path(root)

    @contextmanager
    def open_run(self, root, value, *, shared=False):
        version = value["recovery"]["run_id"]
        if not release_version(version):
            raise p.PolicyError("P5_R03_RELEASE_SCOPE_INVALID")
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, BASE + "/" + version) as fd, lock(fd, shared=shared):
                custody(fd)
                yield fd

    def capture_owner(self, scope):
        version, boot, pid, ticks = scope
        with absolute_dir(self.root) as repo, relative_dir(repo, BASE + "/" + version) as fd, lock(fd):
            custody(fd)
            with relative_dir(fd, ".dry-run-claim", private=True) as claim:
                body = {"schema_version": "pocketlab-lite.p5-r03-release-owner/v1",
                        "version": version, "invocation_digest": p.digest(scope),
                        "workspace": workspace_identity(self.root, repo),
                        "root_digest": p.digest(identity(fd)), "claim_digest": p.digest(identity(claim)),
                        "execution_authorization": False}
                atomic_record(fd, OWNER, body, schema="p5-r03-release-owner")

    def owner_identity(self, fd, value):
        from dev_storage_p5_recovery import invocation_scope
        d = value["recovery"]
        owner = record(fd, OWNER, "p5-r03-release-owner")
        with relative_dir(fd, ".dry-run-claim", private=True) as claim:
            expected = {"schema_version": "pocketlab-lite.p5-r03-release-owner/v1",
                        "version": d["run_id"], "invocation_digest": p.digest(invocation_scope(d)),
                        "workspace": value["workspace"], "root_digest": p.digest(identity(fd)),
                        "claim_digest": p.digest(identity(claim)), "execution_authorization": False}
        if owner != expected:
            raise p.PolicyError("P5_R03_RELEASE_CUSTODY_UNPROVEN")
        return p.digest(owner), owner["root_digest"]

    def validate_owner(self, fd, value):
        d = value["recovery"]
        if self.owner_identity(fd, value) != (d["owner_digest"], d["root_digest"]):
            raise p.PolicyError("P5_R03_OWNER_CHANGED")

    def check_locator(self, root, value, fd):
        with absolute_dir(Path(root)) as repo:
            if workspace_identity(Path(root), repo) != value["workspace"]:
                raise p.PolicyError("P5_R03_WORKSPACE_CHANGED")
            with relative_dir(repo, BASE + "/" + value["recovery"]["run_id"]) as again:
                if identity(again) != identity(fd):
                    raise p.PolicyError("P5_R03_OWNER_ROOT_CHANGED")
        self.validate_owner(fd, value)

    @staticmethod
    def checksums(raw, allowed, required):
        rows = {}
        for line in raw.decode("ascii").splitlines():
            match = re.fullmatch(r"([a-f0-9]{64})  ([A-Za-z0-9_.-]+)", line)
            if not match or match[2] not in allowed or match[2] in rows:
                raise p.PolicyError("P5_R03_RELEASE_CHECKSUM_INVALID")
            rows[match[2]] = match[1]
        if not required <= rows.keys():
            raise p.PolicyError("P5_R03_RELEASE_CHECKSUM_INVALID")
        return rows

    def evidence(self, fd, value, *, verify_bytes=False):
        self.validate_owner(fd, value)
        version = value["recovery"]["run_id"]
        output = read_bounded(fd, "checksums.txt", 65536, private=False)
        required = {"pocketlab-source-" + version + ".tar.gz", "pocketlab-source-provenance.json",
                    "pocketlab-runtime-" + version + ".tar.gz", "pocketlab-bootstrap-" + version + ".tar.gz",
                    "pocketlab-pwa-" + version + ".tar.gz", "pocketlab-pwa-dist-" + version + ".tar.gz",
                    "sbom-association.json"}
        allowed = required | {"pocketlab-iac-" + version + ".tar.gz", "sbom.spdx.json"}
        rows = self.checksums(output, allowed, required)
        provenance = p.decode(read_bounded(fd, "pocketlab-source-provenance.json", 256 * 1024, private=False))
        association = p.decode(read_bounded(fd, "sbom-association.json", 256 * 1024, private=False))
        if ((provenance["source_commit"], provenance["source_tree"]) !=
                (value["source_head"], value["source_tree"])
                or provenance["archive_sha256"] != rows["pocketlab-source-" + version + ".tar.gz"]
                or association["source_sha256"] != provenance["archive_sha256"]
                or ("sbom.spdx.json" in rows and association.get("sbom_sha256") != rows["sbom.spdx.json"])):
            raise p.PolicyError("P5_R03_RELEASE_CHECKSUM_INVALID")
        facts = []
        for name, digest in sorted(rows.items()):
            with open_member(fd, name) as member:
                custody(member)
                info = os.fstat(member)
                if info.st_nlink != 1 or not 0 < info.st_size <= MAX_ASSET:
                    raise p.PolicyError("P5_R03_RELEASE_ASSET_UNPROVEN")
                if verify_bytes and hash_fd(member, MAX_ASSET, seconds=120) != digest:
                    raise p.PolicyError("P5_R03_RELEASE_ASSET_UNPROVEN")
                facts.append([name, identity(member), stat_key(info)])
        with absolute_dir(self.root) as repo:
            canonical = read_bounded(repo, "checksums.txt", 4096, private=False)
            digest = self.checksums(canonical, {"dist.zip"}, {"dist.zip"})["dist.zip"]
            with open_member(repo, "dist.zip") as member:
                custody(member)
                info = os.fstat(member)
                if info.st_nlink != 1 or not 0 < info.st_size <= MAX_ASSET:
                    raise p.PolicyError("P5_R03_RELEASE_ASSET_UNPROVEN")
                if verify_bytes and hash_fd(member, MAX_ASSET, seconds=120) != digest:
                    raise p.PolicyError("P5_R03_RELEASE_ASSET_UNPROVEN")
                facts.append(["canonical-dist", identity(member), stat_key(info)])
        terminal = {"output_checksums": hashlib.sha256(output).hexdigest(),
                    "canonical_checksums": hashlib.sha256(canonical).hexdigest()}
        return terminal, p.digest(facts)

    def expected_ready(self, fd, value, *, verify_bytes=False):
        terminal, effects = self.evidence(fd, value, verify_bytes=verify_bytes)
        return {"schema_version": "pocketlab-lite.p5-r03-release-ready/v1",
                "reservation_id": value["reservation_id"], "binding_digest": binding_digest(value),
                "terminal_digest": p.digest(terminal), "effects_digest": effects,
                "outcome": "completed", "execution_authorization": False}

    def capture_terminal(self, fd, value):
        # The existing final shell callback is the native completion owner.
        self.check_locator(self.root, value, fd)
        if not wrapper_active(value) or not wrapper_authorized(value):
            raise p.PolicyError("P5_R03_WRAPPER_UNPROVEN")
        expected = self.expected_ready(fd, value, verify_bytes=True)
        if exists(fd, OWNER_TERMINAL):
            if record(fd, OWNER_TERMINAL, "p5-r03-release-ready") != expected:
                raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        else:
            atomic_record(fd, OWNER_TERMINAL, expected, schema="p5-r03-release-ready")

    def publish_ready(self, fd, value):
        self.check_locator(self.root, value, fd)
        expected = self.expected_ready(fd, value, verify_bytes=True)
        if record(fd, OWNER_TERMINAL, "p5-r03-release-ready") != expected:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        atomic_record(fd, READY, expected, schema="p5-r03-release-ready")

    def verified_ready(self, fd, value):
        expected = self.expected_ready(fd, value)
        if (record(fd, READY, "p5-r03-release-ready") != expected
                or (exists(fd, OWNER_TERMINAL) and record(fd, OWNER_TERMINAL, "p5-r03-release-ready") != expected)):
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        terminal, _ = self.evidence(fd, value)
        if p.digest(terminal) != expected["terminal_digest"]:
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")
        return terminal

    def verify_effects(self, fd, value):
        if record(fd, READY, "p5-r03-release-ready") != self.expected_ready(fd, value, verify_bytes=True):
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")

    def prove_stopped_incomplete(self, fd, value):
        if not exists(fd, OWNER_TERMINAL):
            raise p.PolicyError("P5_R03_RELEASE_OWNER_FINALIZATION_REQUIRED")
        require_unambiguous_publication(fd)
        if exists(fd, ".checksums.partial"):
            raise p.PolicyError("P5_R03_FINALIZATION_CONFLICT")
        if record(fd, OWNER_TERMINAL, "p5-r03-release-ready") != self.expected_ready(fd, value):
            raise p.PolicyError("P5_R03_TERMINAL_CONFLICT")

    def finalize_incomplete(self, fd, value, *, root):
        if Path(root) != self.root or wrapper_active(value):
            raise p.PolicyError("P5_R03_WRAPPER_ACTIVE")
        self.prove_stopped_incomplete(fd, value)
        self.publish_ready(fd, value)

    def outcome(self, terminal):
        return "completed"

    def notify(self, root):
        from dev_storage_admission import notify_many
        notify_many(root, "releases", "developer-packages")
