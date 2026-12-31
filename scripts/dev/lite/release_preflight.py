"""Protected publisher checks. No M10 reports, submitted receipts or CLI pass flags.

The release signing root authenticates release metadata only. Runtime WebAuthn
consent and the two review purposes cannot authorize a GitHub publication.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

from assurance_catalog import LANES, QUALITY_JOBS, RELEASE_REQUIREMENTS, ROOT, validate
from assurance_receipts import REPO
from assurance_source import DIGEST, decode, digest, git, read, resolve

WORKFLOW = ".github/workflows/release-dist.yml"
PURPOSES = ("prepare", "sign", "publish")
ARTIFACT_GATES = frozenset({"lane:package", "lane:release", "artifact:source-package", "artifact:sbom",
                            "provenance:source", "lifecycle:migration-rollback"})
TRUST = ("trust:time", "trust:anti-rollback", "trust:revocation")


class Denied(ValueError):
    pass


def demand(ok, reason):
    if not ok:
        raise Denied(reason)


def obligations(stage):
    demand(stage in PURPOSES, "unsupported_release_effect")
    validate(LANES)
    required = {item.id for item in LANES if "release" in item.required}
    for item in reversed(LANES):
        if item.id in required:
            required.update(item.deps)
    owners = {"lane:" + row.id: row.task for row in LANES if row.id in required}
    owners.update({"ci:" + name: "GitHub Actions" for name in QUALITY_JOBS})
    owners.update({row["id"]: row["owner"] for row in RELEASE_REQUIREMENTS if "release" in row["mandatory"]})
    owners.update({key: "release trust owner" for key in TRUST})
    if stage == "prepare":
        # Preparing unsigned metadata needs source gates. Artifact qualification,
        # human consent and signatures can only be reconciled at the next boundary.
        return {key: value for key, value in owners.items()
                if key not in ARTIFACT_GATES and key != "owner:approval"}
    return owners


@dataclass(frozen=True)
class Subject:
    commit: str
    tree: str
    tag: str
    channel: str
    definition: str
    build: str
    dist: str
    size: int
    manifest: str
    coordinated: str | None
    public_root: str
    root_version: int
    metadata: str | None
    signed_assets: str | None = None


@dataclass(frozen=True)
class Observation:
    """In-memory output of an independent authority adapter, never deserialized."""
    gate: str
    owner: str
    purpose: str
    binding: str
    scope: str
    status: str
    complete: bool
    revoked: bool
    observed: datetime
    expires: datetime | None
    reference: str


def binding(subject, gate):
    if gate in ARTIFACT_GATES or gate in TRUST or gate == "owner:approval":
        return digest(vars(subject))
    return digest([subject.commit, subject.tree, subject.definition, subject.channel,
                   subject.public_root, subject.root_version])


def reconcile(stage, subject, observations, trusted_now):
    expected = obligations(stage)
    demand(type(subject) is Subject and subject.root_version > 0 and subject.size > 0
           and subject.channel in ("stable", "preview") and (stage == "prepare" or subject.metadata)
           and (stage == "publish") == bool(subject.signed_assets),
           "publisher_subject_invalid")
    demand(isinstance(trusted_now, datetime) and trusted_now.tzinfo is not None, "trusted_time_required")
    seen = set()
    for proof in observations:
        demand(type(proof) is Observation and proof.gate in expected and proof.gate not in seen,
               "unrecognized_or_duplicate_owner")
        seen.add(proof.gate)
        scope = ("OWNER" if proof.gate == "owner:approval" else "ARTIFACT_BOUND"
                 if proof.gate in ARTIFACT_GATES else "EXACT_CANDIDATE")
        demand(proof.owner == expected[proof.gate] and proof.purpose == stage and proof.scope == scope
               and proof.binding == binding(subject, proof.gate) and DIGEST.fullmatch(proof.reference)
               and proof.status == "VERIFIED" and proof.complete is True and proof.revoked is False,
               "protected_evidence_incompatible")
        demand(proof.observed <= trusted_now and (proof.expires is None or trusted_now < proof.expires)
               and (scope != "OWNER" or proof.expires is not None), "protected_evidence_expired")
    demand(seen == set(expected), "protected_evidence_missing")


def asset(path, limit):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        before = os.fstat(stream.fileno())
        demand(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 < before.st_size <= limit
               and before.st_uid == os.geteuid() and not before.st_mode & 0o022, "release_asset_custody")
        value = hashlib.file_digest(stream, "sha256").hexdigest()
        after = os.fstat(stream.fileno())
        demand(before.st_ctime_ns == after.st_ctime_ns and os.path.samestat(after, path.lstat()),
               "release_asset_changed")
        return value, before.st_size


def observe(stage, assets, tag, commit, channel, root, payload=None):
    from prepare_trusted_release_candidate import metadata_version
    from api_fastapi.services.lite_release_trust import ReleaseMetadata, _parse
    demand(stage in PURPOSES and (stage == "prepare") == (payload is None), "invalid_stage_payload")
    metadata_version(tag)
    env = os.environ
    demand(env["GITHUB_REPOSITORY"] == REPO and env["GITHUB_JOB"] == "publish-trusted"
           and env["GITHUB_EVENT_NAME"] in ("workflow_dispatch", "push")
           and env["GITHUB_WORKFLOW_REF"] == REPO + "/" + WORKFLOW + "@" + env["GITHUB_REF"]
           and env["GITHUB_REF"] == ("refs/heads/main" if env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
                                     else "refs/tags/" + tag)
           and env["GITHUB_SHA"] == env["GITHUB_WORKFLOW_SHA"] == commit, "publisher_identity_invalid")
    for field in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"):
        demand(re.fullmatch("[1-9][0-9]{0,19}", env[field]), "publisher_attempt_invalid")
    demand(tag == env["RELEASE_TAG"] and channel == ("preview" if env.get("PRERELEASE") == "true"
                                                    else "stable"), "publisher_target_changed")
    demand(str(root.version) == env["ROOT_VERSION"] and root.repository == REPO and root.workflow == WORKFLOW,
           "protected_root_version_required")
    head, tree = resolve(ROOT, "HEAD")
    demand(head == commit and not git(ROOT, "status", "--porcelain", "--untracked-files=no"),
           "clean_publisher_source_required")
    # Existing checkout authentication only. No operator-supplied remote or ref.
    remote = subprocess.check_output(["git", "ls-remote", "--exit-code",
        "https://github.com/" + REPO + ".git", "refs/heads/main"], cwd=ROOT,
        stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
    demand(remote.strip() == (commit + "\trefs/heads/main").encode(), "publisher_main_changed")
    dist, size = asset(assets / "dist.zip", 256 * 1024**2)
    demand(read(assets, "checksums.txt", 512) == (dist + "  dist.zip\n").encode(), "dist_checksum_invalid")
    raw = read(assets, "pocketlab-lite-release.json", 262144)
    manifest = decode(raw)
    demand(manifest["artifact_sha256"] == dist and manifest["product"] == "pocket-lab-lite"
           and manifest["artifact"] == "dist.zip" and manifest["target"] == "web-pwa"
           and manifest["release_tag"] == tag and manifest["source_commit"] == commit, "manifest_changed")
    coordinated = None
    name = "pocketlab-lite-source.zip"
    if "coordinated_source" in manifest:
        coordinated, _ = asset(assets / name, 256 * 1024**2)
        source = manifest["coordinated_source"]
        demand(source["sha256"] == coordinated and source["source_commit"] == commit
               and source["artifact"] == name, "coordinated_source_changed")
    else:
        demand(not os.path.lexists(assets / name), "unexpected_coordinated_source")
    if payload is not None:
        meta = _parse(ReleaseMetadata, payload)
        demand(meta.version == metadata_version(tag) and meta.release_tag == tag and meta.channel == channel
               and meta.source_commit == commit and meta.artifact_sha256 == dist
               and meta.release_manifest_sha256 == digest(raw) and meta.root_version == root.version,
               "publisher_payload_changed")
        directory = (assets if stage == "publish" else
                     Path(env["RUNNER_TEMP"]) / "pocketlab-trusted-release")
        for key, suffix in (("capability_manifest_sha256", "capabilities"),
                            ("migration_inventory_sha256", "migration-inventory"),
                            ("policy_sha256", "policy-inventory")):
            observed, _ = asset(directory / ("pocketlab-lite-" + suffix + ".json"), 2_000_000)
            demand(getattr(meta, key) == observed, "publisher_inventory_changed")
    signed_assets = None
    if stage == "publish":
        from api_fastapi.services.lite_release_trust import Envelope, _decode
        envelope = read(assets, "pocketlab-lite-trust.dsse.json", 262144)
        demand(_decode(_parse(Envelope, envelope).payload) == payload, "publisher_envelope_changed")
        signed_assets = digest([digest(envelope),
                                asset(assets / "pocketlab-lite-provenance.jsonl", 16 * 1024**2)])
    build, _ = asset(assets / "pocketlab-lite-build-provenance.jsonl", 8 * 1024**2)
    return Subject(commit, tree, tag, channel, digest([tree, digest(read(ROOT, WORKFLOW)), obligations("sign")]),
                   digest([env["GITHUB_RUN_ID"], env["GITHUB_RUN_ATTEMPT"], build]),
                   dist, size, digest(raw), coordinated, digest(root.model_dump(mode="json")), root.version,
                   digest(payload) if payload is not None else None, signed_assets)


def protected_observations(stage, subject):
    # There is no current protected reader for independent publisher claims or
    # the device's durable floors/time snapshot in this job. Never reinterpret
    # runtime consent, PR evidence, environment strings or the signing root.
    raise Denied("protected_qualification_and_publisher_authority_unavailable")


def preflight(stage, assets, tag, commit, channel, root, payload=None):
    from api_fastapi.services.lite_release_trust import ReleaseMetadata, _parse, _expiry
    subject = observe(stage, assets, tag, commit, channel, root, payload)
    trusted_now, observations = protected_observations(stage, subject)
    reconcile(stage, subject, observations, trusted_now)
    _expiry(root.expires, trusted_now)
    if payload is not None:
        _expiry(_parse(ReleaseMetadata, payload).expires, trusted_now)
    demand(observe(stage, assets, tag, commit, channel, root, payload) == subject, "release_inputs_changed")


if __name__ == "__main__":
    try:
        from prepare_trusted_release_candidate import metadata_version
        from api_fastapi.services.lite_release_trust import Root, _parse, Envelope, _decode
        root = _parse(Root, os.environ["POCKETLAB_RELEASE_PUBLIC_ROOT"].encode())
        stage = sys.argv[1]
        demand(len(sys.argv) == 2 and stage in PURPOSES, "invalid_phase")
        payload = None
        if stage == "sign":
            directory = Path(os.environ["RUNNER_TEMP"]) / "pocketlab-trusted-release"
            payload = read(directory, "unsigned-release-metadata.json", 262144)
        elif stage == "publish":
            envelope = _parse(Envelope, read(ROOT, "pocketlab-lite-trust.dsse.json", 262144))
            payload = _decode(envelope.payload)
        preflight(stage, ROOT, os.environ["RELEASE_TAG"], os.environ["GITHUB_SHA"],
                  "preview" if os.environ.get("PRERELEASE") == "true" else "stable", root, payload)
    except Denied as error:
        raise SystemExit(str(error)) from None
    except Exception:
        raise SystemExit("protected_publisher_preflight_unavailable") from None
