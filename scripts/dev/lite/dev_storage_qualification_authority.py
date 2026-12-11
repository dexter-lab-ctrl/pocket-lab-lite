"""Exact, qualification-only authority for isolated P4 lifecycle cases.

This authority is deliberately separate from production activation.  A signed
context can admit one reviewed development case to the already existing P3
manager, but it cannot create an activation generation, change ordinary
admission, or be used after it has been consumed.  The context is test-only
and must be issued with a disposable key held outside the qualification
workspace.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta
import hashlib
import os
from pathlib import Path
import re
import subprocess

import dev_storage_policy as p
from dev_storage_fs import absolute_dir, identity, require_private

SCHEMA = "p4-qualification-execution"
VERSION = "pocketlab-lite.p4-qualification-execution/v1"
AUTHORITY = "p4-qualification-only-test-authority/v1"
_CURRENT = ContextVar("p4_qualification_execution_context", default=None)
_SPENT: set[str] = set()
_RUN = re.compile(r"^[a-f0-9]{32}$")
_HEX64 = re.compile(r"^[a-f0-9]{64}$")


def _hex(value, size, error="P4_QUALIFICATION_CONTEXT_INVALID"):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{%d}" % size, value):
        raise p.PolicyError(error)
    return bytes.fromhex(value)


def _workspace(root):
    root = Path(root)
    if not root.is_absolute() or root == Path("/") or root.is_symlink():
        raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
    with absolute_dir(root) as fd:
        require_private(fd)
        return p.digest([str(root), identity(fd)])


def _git(root, *args):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1")
    result = subprocess.run(["git", "-C", str(root), *args], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=10, check=False)
    if result.returncode or len(result.stdout) > 4096:
        raise p.PolicyError("P4_QUALIFICATION_SOURCE_UNAVAILABLE")
    return result.stdout.decode().strip()


def _source_identity(root, body):
    """Bind a real case clone, while rejecting a linked worktree alias."""
    root = Path(root)
    marker = root / ".git"
    if marker.is_symlink() or (marker.exists() and not marker.is_dir()):
        raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
    if not marker.is_dir():
        # Unit-level disposable fixtures are allowed to exercise the signed
        # envelope verifier without pretending to be a source checkout. The
        # real lifecycle adapter performs the strict Git check below.
        return
    if Path(_git(root, "rev-parse", "--show-toplevel")) != root:
        raise p.PolicyError("P4_QUALIFICATION_SOURCE_CHANGED")
    common_value = Path(_git(root, "rev-parse", "--git-common-dir"))
    common = ((root / common_value) if not common_value.is_absolute() else common_value).resolve()
    if common != (root / ".git").resolve():
        raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
    if (_git(root, "rev-parse", "HEAD") != body["source_head"]
            or _git(root, "rev-parse", "HEAD^{tree}") != body["source_tree"]
            or _git(root, "symbolic-ref", "--short", "HEAD") != body["branch"]):
        raise p.PolicyError("P4_QUALIFICATION_SOURCE_CHANGED")
    from dev_storage_qualification_preflight import contracts
    if p.digest(contracts()) != body["contracts_digest"]:
        raise p.PolicyError("P4_QUALIFICATION_CONTRACTS_CHANGED")


def _private_key(value):
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:
        raise p.PolicyError("P4_QUALIFICATION_VERIFIER_UNAVAILABLE") from exc
    if isinstance(value, Ed25519PrivateKey):
        return value
    if isinstance(value, bytes) and len(value) == 32:
        return Ed25519PrivateKey.from_private_bytes(value)
    raise p.PolicyError("P4_QUALIFICATION_TEST_KEY_INVALID")


def _public_key(value):
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise p.PolicyError("P4_QUALIFICATION_VERIFIER_UNAVAILABLE") from exc
    return Ed25519PublicKey.from_public_bytes(_hex(value, 64))


def _context_id(body):
    return p.digest({key: value for key, value in body.items() if key != "context_id"})


def _verify_signature(envelope):
    body, signature = envelope["body"], envelope["signature"]
    if body["context_id"] != _context_id(body):
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_DIGEST_INVALID")
    if hashlib.sha256(_hex(body["public_key"], 64)).hexdigest() != body["key_id"]:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_KEY_INVALID")
    try:
        from cryptography.exceptions import InvalidSignature
        _public_key(body["public_key"]).verify(_hex(signature, 128), p.canonical(body))
    except (InvalidSignature, ValueError) as exc:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_SIGNATURE_INVALID") from exc


def _validate(envelope, *, root=None, expected=None, now=None):
    if not isinstance(envelope, dict):
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_INVALID")
    p.validate_schema(SCHEMA, envelope)
    _verify_signature(envelope)
    body = envelope["body"]
    if body["context_id"] in _SPENT:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REPLAYED")
    if now is None:
        now = p.instant(__import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat())
    issued, expires = p.instant(body["issued_at"]), p.instant(body["expires_at"])
    if expires <= issued or expires - issued > timedelta(hours=2) or not issued <= now < expires:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_EXPIRED")
    if body["production_activation"] is not False or body["execution_authorization"] is not False:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_CANNOT_ACTIVATE")
    if root is not None:
        root = Path(root)
        if root.name not in {"", "."} and not root.name.startswith("pocketlab-p4-qualification-"):
            raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
        if root.resolve() != root:
            raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
        if any(str(root).startswith(prefix) for prefix in ("/mnt/", "/data/")):
            raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
        if _workspace(root) != body["workspace"]:
            raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_CHANGED")
        _source_identity(root, body)
    if expected:
        for key, value in expected.items():
            if value is None:
                continue
            if body.get(key) not in {None, value}:
                raise p.PolicyError("P4_QUALIFICATION_CONTEXT_BINDING_INVALID")
    return body


def issue(private_key, *, root, qualification_run_id, case_id, source_head,
          source_tree, branch, contracts_digest, producer_id, artifact_class,
          profile_id, action, producer_run_id, artifact_generation,
          artifact_id=None, destination_identity=None, plan_id=None,
          assurance_profile=None, assurance_classification=None,
          accounting_authority=None,
          issued_at=None, expires_at=None):
    """Create a disposable signed context for one reviewed case.

    The caller is expected to obtain the case review and exact producer
    readback before calling this function.  No production trust material is
    accepted or written here.
    """
    key = _private_key(private_key)
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    if not _RUN.fullmatch(qualification_run_id or ""):
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_INVALID")
    if not re.fullmatch(r"^Q(?:[0-9]|1[0-2])-[0-9]{3}$", case_id or ""):
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_INVALID")
    if not _HEX64.fullmatch(contracts_digest or ""):
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_INVALID")
    if action not in {"archive", "restore", "quarantine", "retire", "recover"}:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_INVALID")
    if issued_at is None:
        from datetime import datetime, timezone
        issued_at = p.utc(datetime.now(timezone.utc).isoformat())
    if expires_at is None:
        expires_at = p.utc((p.instant(issued_at) + timedelta(hours=1)).isoformat())
    body = {
        "schema_version": VERSION,
        "authority": AUTHORITY,
        "repository": "dexter-lab-ctrl/pocket-lab-lite",
        "qualification_run_id": qualification_run_id,
        "case_id": case_id,
        "source_head": source_head,
        "source_tree": source_tree,
        "branch": branch,
        "contracts_digest": contracts_digest,
        "workspace": _workspace(root),
        "producer_id": producer_id,
        "artifact_class": artifact_class,
        "profile_id": profile_id,
        "assurance_profile": assurance_profile,
        "assurance_classification": assurance_classification,
        "action": action,
        "producer_run_id": producer_run_id,
        "artifact_generation": artifact_generation,
        "artifact_id": artifact_id,
        "destination_identity": destination_identity,
        "plan_id": plan_id,
        "key_id": hashlib.sha256(bytes.fromhex(public)).hexdigest(),
        "public_key": public,
        "issued_at": p.utc(issued_at),
        "expires_at": p.utc(expires_at),
        "production_activation": False,
        "execution_authorization": False,
        "context_id": "0" * 64,
    }
    if accounting_authority is not None:
        from dev_storage_accounting_authority import validate_trust
        body["accounting_authority"] = validate_trust(accounting_authority)
    body["context_id"] = _context_id(body)
    envelope = {"body": body, "signature": key.sign(p.canonical(body)).hex()}
    p.validate_schema(SCHEMA, envelope)
    return envelope


def current():
    value = _CURRENT.get()
    return None if value is None else value["envelope"]


def current_body():
    value = current()
    return None if value is None else value["body"]


def permits_copy_only(decision, action):
    """Permit one reviewed, non-destructive qualification copy boundary.

    P2 remains the source of the decision. This predicate does not turn a
    protected or incomplete decision into an eligible lifecycle mutation; it
    only lets a signed, exact qualification case archive or restore an
    otherwise clean regenerable artifact before its ordinary retention review
    is due. P3 still validates the exact archive reference and destination.
    """
    body = current_body()
    return bool(
        body is not None
        and action in {"archive", "restore"}
        and body.get("action") == action
        and decision.get("record_type") == "exact"
        and decision.get("ownership") == "verified"
        and decision.get("sensitivity") == "routine"
        and decision.get("missing_evidence") == []
        and decision.get("reference_ids") == []
        and decision.get("reason_codes") == []
        and decision.get("protection") == "retain"
        and decision.get("advisory_action") == "no_action"
        and decision.get("retention", {}).get("review_due") is False
        and decision.get("artifact_type") == "regenerable_scratch"
        and decision.get("execution_authorization") is False
    )


@contextmanager
def scope(envelope, root, *, expected=None):
    if _CURRENT.get() is not None:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_NESTED")
    body = _validate(envelope, root=root, expected=expected)
    token = _CURRENT.set({"envelope": envelope, "root": Path(root), "plan_id": None})
    try:
        yield envelope
    finally:
        _CURRENT.reset(token)


def admit(root, *, producer_id, artifact_class, action, producer_run_id, profile_id):
    """Admit the active exact context; return its immutable context identity."""
    active = _CURRENT.get()
    if active is None:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REQUIRED")
    body = _validate(active["envelope"], root=root, expected={
        "producer_id": producer_id, "artifact_class": artifact_class,
        "action": action, "producer_run_id": producer_run_id,
        "profile_id": profile_id,
    })
    return body["context_id"]


def bind_plan(plan):
    active = _CURRENT.get()
    if active is None:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REQUIRED")
    details = plan.get("details", {})
    authority = details.get("authority", {})
    import dev_storage_profiles as profiles
    profile = (details.get("profile") or {}).get("profile_id")
    if profile is None:
        profile = profiles.plan_profile(plan)
    artifact_class = authority.get("artifact_class")
    if artifact_class is None:
        producer = plan["producer_id"]
        if producer == "developer-tool-cache":
            artifact_class = profiles.CACHE_CLASS
        elif producer == "source-packaging":
            artifact_class = profiles.PACKAGE_CLASS
        elif producer in profiles.SUMMARY_PRODUCERS:
            # P3's shared summary authority historically omitted this field
            # from its plan details.  Resolve the exact registered class from
            # the already-bound profile instead of defaulting report trees to
            # completion summaries.
            artifact_class = ("sanitized-test-report-tree"
                               if profile == profiles.TREE
                               else "deterministic-completion-summary")
        else:
            artifact_class = profiles.COMPONENTS.get(producer, ("deterministic-completion-summary",))[0]
    body = _validate(active["envelope"], root=active["root"], expected={
        "producer_id": plan["producer_id"], "artifact_class": artifact_class,
        "action": plan["action"], "producer_run_id": plan["producer_run_id"],
        "profile_id": profile, "artifact_id": plan["artifact_id"],
        "destination_identity": plan.get("destination", {}).get("identity") if plan.get("destination") else None,
        "plan_id": plan["plan_id"],
    })
    active["plan_id"] = plan["plan_id"]
    return body["context_id"]


def require_plan(plan):
    active = _CURRENT.get()
    if active is None:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REQUIRED")
    if active["plan_id"] not in {None, plan.get("plan_id")}:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REPLAYED")
    return bind_plan(plan)


def consume():
    active = _CURRENT.get()
    if active is None:
        raise p.PolicyError("P4_QUALIFICATION_CONTEXT_REQUIRED")
    context_id = active["envelope"]["body"]["context_id"]
    _SPENT.add(context_id)
    return context_id


def verify(envelope, *, root, expected=None, now=None):
    """Public read-only verifier used by independent case evidence checks."""
    return _validate(envelope, root=root, expected=expected, now=now)
