"""P4 signed qualification evidence and append-only activation generations.

Trust is provisioned separately from activation. The qualification signer must
be controlled outside the lifecycle manager; no private key is stored here.
Local history is checked against an independently controlled signed anchor.
All writes require the caller to hold the existing store domain lock.
"""
from __future__ import annotations

from datetime import timedelta
import hashlib
import os
import re
import uuid

import dev_storage_policy as p
import dev_storage_profiles as profiles
import dev_storage_assurance as assurance
import dev_storage_case_evidence as case_evidence
import dev_storage_accounting_trust as accounting_trust
import dev_storage_trust_anchor as anchor
from dev_storage_authority import workspace_identity
from dev_storage_fs import relative_dir
from dev_storage_planning import check_id, now_utc
from dev_storage_receipts import atomic_bytes, atomic_record, exists, record

VERSION = "pocketlab-lite.p4-activation-event/v2"
EVIDENCE_VERSION = "pocketlab-lite.p4-qualification-evidence/v1"
TRUST = "p4-qualification-trust.json"
TRUST_EVENTS = "p4-qualification-trust-events"
MAX_TRUST_EVENTS = 32
MAX_EVENTS = 128
MAX_EVIDENCE = 32 * 1024
MAX_VALIDITY = timedelta(days=7)
MIGRATION_RECEIPT = "p4-anchor-migration-reconciliation.json"
MIGRATION_INTENT = "p4-anchor-migration-intent.json"
MIGRATION_LINEAGE = "p4-anchor-migration-lineage.json"
HISTORICAL_ASSOCIATIONS = "p4-historical-source-associations.json"
ACCOUNTING_TRUST_POLICY = "p4-accounting-trust-policy.json"
SCENARIOS = tuple("Q" + str(i) for i in range(13))


def _hex(value, size):
    if not isinstance(value, str) or not re.fullmatch("[a-f0-9]{" + str(size) + "}", value):
        raise p.PolicyError("P4_QUALIFICATION_KEY_OR_SIGNATURE_INVALID")
    return bytes.fromhex(value)


def _trust_workspace(store, root, *, workspace=None):
    """Resolve the explicitly recorded P4 workspace without guessing one.

    Fresh installation keeps the P3 evidence domain in the repository, while
    the enrolled C3 service may be bound to a protected qualification
    workspace.  Once the trust record exists, that root-owned record is the
    only acceptable source for the external workspace.  Before it exists, the
    historical repository-local default is retained for compatibility.
    """
    if workspace is not None:
        if (not isinstance(workspace, str)
                or not re.fullmatch(r"[a-f0-9]{64}", workspace)):
            raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
        return workspace
    if not exists(store.domain, TRUST):
        return workspace_identity(root, store.root)
    body = store.unseal(record(store.domain, TRUST))
    if (set(body) != {"schema_version", "workspace", "key", "key_id"}
            or body["schema_version"] != "pocketlab-lite.p4-qualification-trust/v1"
            or not isinstance(body["workspace"], str)
            or not re.fullmatch(r"[a-f0-9]{64}", body["workspace"])
            or body["key_id"] != hashlib.sha256(_hex(body["key"], 64)).hexdigest()):
        raise p.PolicyError("P4_QUALIFICATION_TRUST_INVALID")
    return body["workspace"]


def _initial_trust(store, root, *, workspace=None):
    if not exists(store.domain, TRUST):
        raise p.PolicyError("P4_QUALIFICATION_TRUST_REQUIRED")
    body = store.unseal(record(store.domain, TRUST))
    target_workspace = _trust_workspace(store, root, workspace=workspace)
    if (set(body) != {"schema_version", "workspace", "key", "key_id"}
            or body["schema_version"] != "pocketlab-lite.p4-qualification-trust/v1"
            or body["workspace"] != target_workspace
            or body["key_id"] != hashlib.sha256(_hex(body["key"], 64)).hexdigest()):
        raise p.PolicyError("P4_QUALIFICATION_TRUST_INVALID")
    return body


def _verify_signature(key, signature, body, *, failure="P4_QUALIFICATION_SIGNATURE_INVALID"):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise p.PolicyError("P4_QUALIFICATION_VERIFIER_UNAVAILABLE") from exc
    try:
        Ed25519PublicKey.from_public_bytes(_hex(key, 64)).verify(
            _hex(signature, 128), p.canonical(body))
    except (InvalidSignature, ValueError) as exc:
        raise p.PolicyError(failure) from exc


def _trust_history(store, root, *, workspace=None):
    initial = _initial_trust(store, root, workspace=workspace)
    if not exists(store.domain, TRUST_EVENTS):
        return initial, []
    events = []
    previous = initial
    key_ids = {initial["key_id"]}
    with store.directory(TRUST_EVENTS) as fd:
        names = []
        with os.scandir(fd) as entries:
            for entry in entries:
                if (len(names) >= MAX_TRUST_EVENTS or not re.fullmatch(r"[0-9]{3}\.json", entry.name)
                        or not entry.is_file(follow_symlinks=False)):
                    raise p.PolicyError("P4_TRUST_HISTORY_UNCERTAIN")
                names.append(entry.name)
        for sequence, name in enumerate(sorted(names), 1):
            if name != f"{sequence:03d}.json":
                raise p.PolicyError("P4_TRUST_HISTORY_UNCERTAIN")
            event = store.unseal(record(fd, name))
            p.validate_schema("p4-qualifier-rotation", event)
            body = event["body"]
            if (body["sequence"] != sequence or body["workspace"] != initial["workspace"]
                    or body["previous"] != (p.digest(events[-1]) if events else p.digest(initial))
                    or body["old_key_id"] != previous["key_id"]
                    or body["new_key_id"] != hashlib.sha256(_hex(body["new_key"], 64)).hexdigest()
                    or body["new_key_id"] in key_ids
                    or (events and p.instant(body["at"]) <= p.instant(events[-1]["body"]["at"]))):
                raise p.PolicyError("P4_TRUST_HISTORY_UNCERTAIN")
            _verify_signature(previous["key"], event["old_signature"], body, failure="P4_TRUST_ROTATION_SIGNATURE_INVALID")
            _verify_signature(body["new_key"], event["new_signature"], body, failure="P4_TRUST_ROTATION_SIGNATURE_INVALID")
            key_ids.add(body["new_key_id"])
            previous = {**initial, "key": body["new_key"], "key_id": body["new_key_id"]}
            events.append(event)
    return initial, events


def _trust(store, root, at=None, *, workspace=None):
    initial, events = _trust_history(store, root, workspace=workspace)
    for event in events:
        body = event["body"]
        if at is not None and p.instant(body["at"]) > p.instant(at):
            break
        initial = {**initial, "key": body["new_key"], "key_id": body["new_key_id"]}
    return initial


def rotation_binding(store, root, public_key, at):
    initial, events = _trust_history(store, root)
    current = _trust(store, root)
    raw = _hex(public_key, 64)
    if len(events) >= MAX_TRUST_EVENTS:
        raise p.PolicyError("P4_TRUST_HISTORY_LIMIT")
    key_id = hashlib.sha256(raw).hexdigest()
    if (key_id == initial["key_id"] or any(event["body"]["new_key_id"] == key_id for event in events)
            or (events and p.instant(at) <= p.instant(events[-1]["body"]["at"]))):
        raise p.PolicyError("P4_TRUST_ROTATION_REPLAY_OR_CLOCK")
    return {"schema_version": "pocketlab-lite.p4-qualifier-rotation/v1",
            "workspace": initial["workspace"], "sequence": len(events) + 1,
            "previous": p.digest(events[-1]) if events else p.digest(initial),
            "old_key_id": current["key_id"], "new_key_id": key_id,
            "new_key": public_key, "at": p.utc(at)}


def rotate_trust(store, root, event, intent, at):
    """Explicit dual-signed transition; resume only an identical external prepare."""
    store.require_clear()
    p.validate_schema("p4-qualifier-rotation", event)
    body = event["body"]
    event_id = p.digest(event)
    if intent != "rotate-qualifier:" + body["old_key_id"] + ":" + body["new_key_id"] + ":" + event_id:
        raise p.PolicyError("P4_EXPLICIT_TRUST_ROTATION_REQUIRED")
    state = _anchor_state(store, root)
    client = anchor.client_for(root)
    view = client.request(state["workspace"], "read")
    current, pending = view["current"], view["pending"]
    if current is not None:
        # Rotation retries also retain the original migration reconciliation.
        _require_migration_receipt(store, current["state"], current, client.key,
                                   origin=view["migration_origin"])
    initial, events = _trust_history(store, root)

    def exact(candidate):
        return (candidate is not None and candidate["scope"] == "trust"
                and candidate["transition"] == "rotate"
                and candidate["previous_record"] == body["previous"]
                and candidate["state"]["trust"] == {"generation": body["sequence"] + 1, "head": event_id}
                and candidate["state"]["scopes"] == state["scopes"]
                and p.instant(body["at"]) <= p.instant(candidate["at"]) <= p.instant(at)
                and p.instant(candidate["at"]) - p.instant(body["at"]) <= timedelta(minutes=5))

    result = {"key_id": body["new_key_id"], "rotation_id": event_id,
              "execution_authorization": False}
    if events and events[-1] == event:
        # Local record already fsynced. The historical verifier above checked
        # both signatures and predecessor. Only the exact external transition
        # may be acknowledged; an older rotation cannot become current again.
        candidate = pending if pending is not None else current
        if not exact(candidate) or candidate["state"] != state:
            raise p.PolicyError("P4_TRUST_ROTATION_REPLAY_OR_CLOCK")
        _reconcile_anchor(store, client, state, "reconcile-anchor:" + p.digest(candidate), candidate, view)
        return result

    expected = rotation_binding(store, root, body["new_key"], body["at"])
    if body != expected:
        raise p.PolicyError("P4_EXPLICIT_TRUST_ROTATION_REQUIRED")
    old = _trust(store, root)
    _verify_signature(old["key"], event["old_signature"], body, failure="P4_TRUST_ROTATION_SIGNATURE_INVALID")
    _verify_signature(body["new_key"], event["new_signature"], body, failure="P4_TRUST_ROTATION_SIGNATURE_INVALID")
    if pending is not None:
        next_state = {**state, "trust": {"generation": body["sequence"] + 1, "head": event_id}}
        if (not exact(pending) or pending["state"] != next_state
                or current is None or current["state"] != state
                or pending["previous"] != p.digest(current)
                or pending["sequence"] != current["sequence"] + 1):
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        candidate = pending
        if view["migration_origin"] is not None:
            _write_migration_lineage(store, current, pending=candidate)
    else:
        issued, now = p.instant(body["at"]), p.instant(at)
        if not issued <= now or now - issued > timedelta(minutes=5):
            raise p.PolicyError("P4_TRUST_ROTATION_STALE_OR_FUTURE")
        client, candidate = _prepare_anchor(store, root, "trust", event_id, body["previous"], "rotate", at)
    with relative_dir(store.domain, TRUST_EVENTS, create=True, private=True) as fd:
        atomic_record(fd, f"{body['sequence']:03d}.json", store.seal(event))
    _commit_anchor(store, client, _anchor_state(store, root), candidate)
    return result


def trust_status(store, root):
    checkpoint = _current_anchor(store, root, now_utc(), read_only=True)
    initial, events = _trust_history(store, root)
    return {"key_id": _trust(store, root)["key_id"], "generation": len(events) + 1,
            "history_digest": p.digest(events[-1]) if events else p.digest(initial),
            "anchor_checkpoint": p.digest(checkpoint), "execution_authorization": False}


def provision_trust(store, root, public_key, intent, *, at=None, client=None, workspace=None):
    store.require_clear()
    raw = _hex(public_key, 64)
    key_id = hashlib.sha256(raw).hexdigest()
    if intent != "trust-qualifier:" + key_id:
        raise p.PolicyError("P4_EXPLICIT_TRUST_REQUIRED")
    target_workspace = (workspace if workspace is not None
                        else workspace_identity(root, store.root))
    if (not isinstance(target_workspace, str)
            or not re.fullmatch(r"[a-f0-9]{64}", target_workspace)):
        raise p.PolicyError("P4_QUALIFICATION_WORKSPACE_INVALID")
    body = {"schema_version": "pocketlab-lite.p4-qualification-trust/v1",
            "workspace": target_workspace,
            "key": public_key, "key_id": key_id}
    client = client or anchor.client_for(root)
    if exists(store.domain, TRUST):
        # Exact replay is safe only when both the local trust record and the
        # externally anchored first checkpoint are present and identical.
        # A record without its committed checkpoint remains uncertain.
        existing = _initial_trust(store, root, workspace=target_workspace)
        if existing != body:
            raise p.PolicyError("P4_QUALIFICATION_TRUST_CHANGED")
        state = _anchor_state(store, root, workspace=target_workspace)
        view = client.request(state["workspace"], "read")
        current, pending = view["current"], view["pending"]
        expected_state = {"workspace": state["workspace"],
                          "trust": {"generation": 1, "head": p.digest(body)},
                          "scopes": {}}
        if (pending is not None or current is None
                or current.get("sequence") != 1
                or current.get("previous") is not None
                or current.get("previous_record") is not None
                or current.get("scope") != "trust"
                or current.get("transition") != "bootstrap"
                or current.get("activation_generation") != 0
                or current.get("trust_generation") != 1
                or current.get("revoked") is not False
                or current.get("state") != expected_state
                or current.get("state_digest") != p.digest(expected_state)
                or state != expected_state):
            raise p.PolicyError("P4_QUALIFICATION_TRUST_RECONCILIATION_REQUIRED")
        return {"key_id": key_id, "checkpoint_digest": p.digest(current),
                "execution_authorization": False, "replayed": True}
    client, candidate = _prepare_anchor(
        store, root, "trust", p.digest(body), None, "bootstrap", at or now_utc(),
        client=client, workspace=target_workspace)
    atomic_record(store.domain, TRUST, store.seal(body))
    _commit_anchor(store, client, _anchor_state(store, root, workspace=target_workspace), candidate)
    return {"key_id": key_id, "checkpoint_digest": p.digest(candidate),
            "execution_authorization": False, "replayed": False}


SUMMARY_CLASS = "deterministic-completion-summary"
REPORT_CLASS = "sanitized-test-report-tree"
CLASS_PROFILES = {SUMMARY_CLASS: profiles.SMALL, REPORT_CLASS: profiles.TREE,
                  profiles.PACKAGE_CLASS: profiles.PACKAGE, profiles.CACHE_CLASS: profiles.CACHE,
                  **{value[0]: profiles.SMALL for value in profiles.COMPONENTS.values()}}


def binding(store, root, producer, integration_digest, capabilities, *, artifact_class=SUMMARY_CLASS):
    return binding_for_workspace(workspace_identity(root, store.root), producer,
                                 integration_digest, capabilities, artifact_class=artifact_class)


def binding_for_workspace(workspace, producer, integration_digest, capabilities, *, artifact_class=SUMMARY_CLASS):
    if artifact_class not in profiles.classes_for(producer):
        raise p.PolicyError("P4_ARTIFACT_CLASS_UNSUPPORTED")
    return {"repository": "dexter-lab-ctrl/pocket-lab-lite",
            "workspace": workspace,
            "producer_id": producer, "artifact_class": artifact_class,
            "capabilities": sorted(capabilities), **profiles.binding(CLASS_PROFILES[artifact_class]),
            "integration_digest": integration_digest,
            "policy_digest": p.digest(p.load_json(p.CONTRACT / "policy.json")),
            "registry_digest": p.digest(p.load_json(p.CONTRACT / "producer-registry.json")),
            "contract_digest": p.digest([(path.name, hashlib.sha256(path.read_bytes()).hexdigest())
                                          for path in sorted(p.CONTRACT.glob("*.schema.json"))])}


def verify(store, root, evidence, expected, at, *, historical=False, case_bundle=None):
    if not isinstance(evidence, dict) or len(p.canonical(evidence)) > MAX_EVIDENCE:
        raise p.PolicyError("P4_QUALIFICATION_EVIDENCE_LIMIT")
    p.validate_schema("p4-qualification-evidence", evidence)
    body = evidence["body"]
    trust = _trust(store, root, at)
    if not historical and trust["key_id"] != _trust(store, root)["key_id"]:
        raise p.PolicyError("P4_TRUST_CLOCK_REGRESSED")
    if body["key_id"] != trust["key_id"] or body["binding"] != expected:
        raise p.PolicyError("P4_QUALIFICATION_BINDING_CHANGED")
    issued, expires, now = map(p.instant, (body["issued_at"], body["expires_at"], at))
    if not issued <= now < expires or expires - issued > MAX_VALIDITY:
        raise p.PolicyError("P4_QUALIFICATION_EXPIRED_OR_FUTURE")
    rows = body["scenarios"]
    if tuple(row["scenario_id"] for row in rows) != SCENARIOS:
        raise p.PolicyError("P4_QUALIFICATION_SCENARIOS_INCOMPLETE")
    if body["manifest_digest"] != p.digest(rows):
        raise p.PolicyError("P4_QUALIFICATION_MANIFEST_CHANGED")
    _verify_signature(trust["key"], evidence["signature"], body)
    if body["schema_version"] == case_evidence.VERSION:
        bundle = case_bundle if case_bundle is not None else case_evidence.load_bundle(store, evidence, historical=historical)
        case_evidence.verify_bundle(root, evidence, bundle, expected, trust, at, historical=historical)
    elif not historical or case_bundle is not None:
        # Legacy digest-only envelopes remain readable for exact already-fenced
        # historical recovery only. They cannot authorize new operations.
        raise p.PolicyError("P4_QUALIFICATION_CASE_RECEIPTS_REQUIRED")
    return p.digest(evidence)


def _require_operational_accounting(store, root, evidence, bundle, at):
    """Admit actual-lifecycle activation only through protected policy readback."""
    metadata = evidence.get("body", {}).get("operational_accounting")
    if not isinstance(metadata, dict):
        raise p.PolicyError("P4_OPERATIONAL_ACCOUNTING_TRUST_REQUIRED")
    if (metadata.get("development_only") is not False
            or metadata.get("execution_authorization") is not False
            or metadata.get("bundle_digest") != p.digest(bundle)
            or metadata.get("source_head") != evidence["body"].get("source_head")
            or metadata.get("source_tree") != evidence["body"].get("source_tree")):
        raise p.PolicyError("P4_OPERATIONAL_ACCOUNTING_TRUST_INVALID")
    try:
        policy = store.unseal(record(store.domain, ACCOUNTING_TRUST_POLICY))
    except (FileNotFoundError, OSError, ValueError, KeyError, TypeError) as exc:
        raise p.PolicyError("P4_OPERATIONAL_ACCOUNTING_TRUST_REQUIRED") from exc
    accounting_trust.validate_policy(policy, expected_root_key_id=metadata["root_key_id"])
    if (metadata["policy_id"] != policy["policy_id"]
            or metadata["policy_version"] != policy["policy_version"]
            or metadata["policy_digest"] != p.digest(policy)
            or metadata["qualification_key_id"] != policy["authorities"]["qualification"]["key_id"]):
        raise p.PolicyError("P4_OPERATIONAL_ACCOUNTING_TRUST_INVALID")
    for kind in ("physical_backing", "service_resource"):
        authority = accounting_trust.authority_for(policy, kind, at=at, new_operation=True)
        if metadata["authority_ids"].get(kind) != authority["authority_id"]:
            raise p.PolicyError("P4_OPERATIONAL_ACCOUNTING_AUTHORITY_CHANGED")
    return True


def _require_standard_assurance(bundle, required):
    """Require a complete Standard bundle without accepting Enhanced proof."""
    receipts = bundle.get("receipts") if isinstance(bundle, dict) else None
    if not isinstance(receipts, list) or not receipts:
        raise p.PolicyError("P4_STANDARD_QUALIFICATION_REQUIRED")
    for receipt in receipts:
        body = receipt.get("body") if isinstance(receipt, dict) else None
        if not isinstance(body, dict) or body.get("assurance_profile") != assurance.STANDARD:
            raise p.PolicyError("P4_STANDARD_ENHANCED_SUBSTITUTION")
        case_id = body.get("case_id")
        case = required.get(case_id)
        if case is None:
            raise p.PolicyError("P4_STANDARD_CASE_UNKNOWN")
        if isinstance(body.get("managed_reservation"), dict):
            if body["managed_reservation"].get("state") != "released":
                raise p.PolicyError("P4_STANDARD_RESERVATION_UNRESOLVED")
        elif (case_evidence.lifecycle_lane(case) is not None
              or case_evidence.real_lane(case) is not None):
            raise p.PolicyError("P4_STANDARD_RESERVATION_EVIDENCE_REQUIRED")
    return True


SCOPES = frozenset({"archive", "restore"})


def scopes_for(artifact_class):
    return SCOPES | {"quarantine", "retire"} if artifact_class == profiles.CACHE_CLASS else SCOPES


def scope_label(producer, capability, artifact_class=SUMMARY_CLASS):
    if artifact_class not in profiles.classes_for(producer):
        raise p.PolicyError("P4_ARTIFACT_CLASS_UNSUPPORTED")
    label = producer if artifact_class == SUMMARY_CLASS else producer + ":" + artifact_class
    if capability is None:
        return label
    if capability not in scopes_for(artifact_class):
        raise p.PolicyError("P4_CAPABILITY_SCOPE_UNSUPPORTED")
    return label + ":" + capability


def _namespace(producer, capability=None, artifact_class=SUMMARY_CLASS):
    return "p4-activation-events-" + p.digest(scope_label(producer, capability, artifact_class))[:24]


def scoped_mode(store, producer, artifact_class=SUMMARY_CLASS):
    return artifact_class != SUMMARY_CLASS or any(exists(store.domain, _namespace(producer, capability, artifact_class)) for capability in SCOPES)


def expected_scope(capability):
    return ["archive", "recover", "restore"] if capability is None else sorted((capability, "recover"))


def _events(store, producer, capability=None, artifact_class=SUMMARY_CLASS):
    namespace = _namespace(producer, capability, artifact_class)
    if not exists(store.domain, namespace):
        return []
    with store.directory(namespace) as fd:
        names = []
        with os.scandir(fd) as entries:
            for entry in entries:
                if len(names) >= MAX_EVENTS or not re.fullmatch(r"[0-9]{3}\.json", entry.name) or not entry.is_file(follow_symlinks=False):
                    raise p.PolicyError("P4_ACTIVATION_HISTORY_UNCERTAIN")
                names.append(entry.name)
        events = []
        seen_evidence, seen_runs, seen_manifests = set(), set(), set()
        for index, name in enumerate(sorted(names), 1):
            if name != f"{index:03d}.json":
                raise p.PolicyError("P4_ACTIVATION_HISTORY_UNCERTAIN")
            event = store.unseal(record(fd, name, limit=MAX_EVIDENCE + 4096))
            p.validate_schema("p4-activation-event", event)
            if (event["sequence"] != index or event["producer_id"] != producer
                    or event["previous"] != (p.digest(events[-1]) if events else None)
                    or (events and p.instant(event["at"]) < p.instant(events[-1]["at"]))):
                raise p.PolicyError("P4_ACTIVATION_HISTORY_UNCERTAIN")
            if (index == 1) != (event["transition"] == "activated"):
                raise p.PolicyError("P4_ACTIVATION_HISTORY_UNCERTAIN")
            if event["transition"] == "revoked":
                if not events or events[-1]["transition"] == "revoked" or event["target"] != p.digest(events[-1]):
                    raise p.PolicyError("P4_ACTIVATION_HISTORY_UNCERTAIN")
            elif event["target"] != (p.digest(events[-1]) if events else None):
                raise p.PolicyError("P4_ACTIVATION_HISTORY_UNCERTAIN")
            if event["evidence"] is not None:
                evidence_body = event["evidence"]["body"]
                evidence_id = p.digest(event["evidence"])
                run = evidence_body.get("qualification_run_id")
                manifest = evidence_body["manifest_digest"]
                if (evidence_id in seen_evidence or manifest in seen_manifests
                        or (run is not None and run in seen_runs)
                        or (events and p.instant(evidence_body["issued_at"]) <= p.instant(events[-1]["at"]))):
                    raise p.PolicyError("P4_QUALIFICATION_EVIDENCE_REPLAY")
                seen_evidence.add(evidence_id)
                seen_manifests.add(manifest)
                if run is not None:
                    seen_runs.add(run)
                binding = evidence_body["binding"]
                if (binding["producer_id"] != producer or binding["artifact_class"] != artifact_class
                        or binding["profile_id"] != CLASS_PROFILES[artifact_class]
                        or binding["capabilities"] != expected_scope(capability)):
                    raise p.PolicyError("P4_ACTIVATION_SCOPE_CHANGED")
            events.append(event)
        return events


def _anchor_scope(producer, artifact_class, capability):
    return ":".join((producer, artifact_class, capability or "legacy", CLASS_PROFILES[artifact_class]))


def _anchor_state(store, root, *, workspace=None):
    store.stable()
    workspace = _trust_workspace(store, root, workspace=workspace)
    trust = None
    if exists(store.domain, TRUST):
        initial, rotations = _trust_history(store, root, workspace=workspace)
        trust = {"generation": len(rotations) + 1,
                 "head": p.digest(rotations[-1]) if rotations else p.digest(initial)}
    elif exists(store.domain, TRUST_EVENTS):
        raise p.PolicyError("P4_TRUST_HISTORY_UNCERTAIN")
    scopes, known = {}, set()
    for producer in sorted(profiles.REAL_PRODUCERS):
        for artifact_class in sorted(profiles.classes_for(producer)):
            for capability in (None, *sorted(scopes_for(artifact_class))):
                known.add(_namespace(producer, capability, artifact_class))
                events = _events(store, producer, capability, artifact_class)
                if events:
                    scopes[_anchor_scope(producer, artifact_class, capability)] = {
                        "generation": len(events), "head": p.digest(events[-1]),
                        "revoked": events[-1]["transition"] == "revoked"}
    with os.scandir(store.domain) as entries:
        for index, entry in enumerate(entries):
            if index >= 4096 or (entry.name.startswith("p4-activation-events-") and entry.name not in known):
                raise p.PolicyError("P4_ANCHOR_HISTORY_SCOPE_UNCERTAIN")
    if scopes and not trust:
        raise p.PolicyError("P4_TRUST_HISTORY_UNCERTAIN")
    return {"workspace": workspace, "trust": trust, "scopes": scopes}


def _prepare_anchor(store, root, scope, head, previous, transition, at, *, client=None,
                    workspace=None):
    state = _anchor_state(store, root, workspace=workspace)
    client = client or anchor.client_for(root)
    next_state = {**state, "scopes": dict(state["scopes"])}
    if scope == "trust":
        old = state["trust"]
        next_state["trust"] = {"generation": (old["generation"] + 1 if old else 1), "head": head}
        generation = 0
    else:
        old = state["scopes"].get(scope)
        generation = old["generation"] + 1 if old else 1
        next_state["scopes"][scope] = {"generation": generation, "head": head,
                                        "revoked": transition == "revoked"}
    current, origin = client.current(state, at, bootstrap=transition == "bootstrap", with_origin=True)
    _require_migration_receipt(store, state, current, client.key, origin=origin)
    candidate = client.prepare(state, next_state, scope=scope, generation=generation,
                               transition=transition, at=at, previous_record=previous)
    if origin is not None:
        _write_migration_lineage(store, current, pending=candidate)
    return client, candidate


def _replace_record(fd, name, value):
    """Replace one explicitly versioned progress pointer after staging."""
    temporary = ".replacement-" + uuid.uuid4().hex
    atomic_bytes(fd, temporary, p.canonical(value) + b"\n", limit=MAX_EVIDENCE + 4096)
    os.replace(temporary, name, src_dir_fd=fd, dst_dir_fd=fd)
    os.fsync(fd)


def _migration_receipt(store):
    if not exists(store.domain, MIGRATION_RECEIPT):
        return None
    value = store.unseal(record(store.domain, MIGRATION_RECEIPT))
    if not isinstance(value, dict):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED")
    try:
        p.validate_schema("p4-migration-reconciliation", value)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED") from exc
    return value


def _lineage_body(receipt, checkpoint, pending=None, *, migration_checkpoint_digest=None):
    if migration_checkpoint_digest is None:
        if checkpoint["schema_version"] != anchor.MIGRATION_VERSION:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_REQUIRED")
        migration_checkpoint_digest = p.digest(checkpoint)
    return {
        "schema_version": "pocketlab-lite.p4-migration-lineage/v1",
        "workspace": checkpoint["workspace"],
        "migration_receipt_digest": p.digest(receipt),
        "migration_checkpoint_digest": migration_checkpoint_digest,
        "current_checkpoint_digest": p.digest(checkpoint),
        "current_sequence": checkpoint["sequence"],
        "current_state_digest": checkpoint["state_digest"],
        "current_previous": checkpoint["previous"],
        "current_transition": checkpoint["transition"],
        "pending_checkpoint_digest": p.digest(pending) if pending is not None else None,
        "pending_sequence": pending["sequence"] if pending is not None else None,
        "pending_state_digest": pending["state_digest"] if pending is not None else None,
        "pending_previous": pending["previous"] if pending is not None else None,
        "execution_authorization": False,
    }


def _read_migration_lineage(store):
    if not exists(store.domain, MIGRATION_LINEAGE):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_REQUIRED")
    value = store.unseal(record(store.domain, MIGRATION_LINEAGE))
    p.validate_schema("p4-migration-lineage", value)
    receipt = _migration_receipt(store)
    if (receipt is None or value["migration_receipt_digest"] != p.digest(receipt)
            or value["migration_checkpoint_digest"] != receipt["checkpoint_digest"]
            or value["workspace"] != receipt["workspace"]
            or value["current_sequence"] < receipt["sequence"]
            or (value["current_sequence"] == receipt["sequence"]
                and (value["current_checkpoint_digest"] != receipt["checkpoint_digest"]
                     or value["current_state_digest"] != receipt["state_digest"]
                     or value["current_previous"] != receipt["previous"]))
            or (value["pending_checkpoint_digest"] is None and any(value[k] is not None for k in
                ("pending_sequence", "pending_state_digest", "pending_previous")))
            or (value["pending_checkpoint_digest"] is not None and
                (value["pending_sequence"] != value["current_sequence"] + 1
                 or value["pending_previous"] != value["current_checkpoint_digest"]
                 or value["pending_state_digest"] is None))):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
    return value


def _write_migration_lineage(store, checkpoint, *, pending=None):
    receipt = _migration_receipt(store)
    if receipt is None:
        return
    migration_digest = receipt["checkpoint_digest"]
    if checkpoint["workspace"] != receipt["workspace"]:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
    digest = p.digest(checkpoint)
    if exists(store.domain, MIGRATION_LINEAGE):
        previous = _read_migration_lineage(store)
        if digest not in {previous["current_checkpoint_digest"], previous["pending_checkpoint_digest"]}:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
        if digest == previous["pending_checkpoint_digest"] and (
                checkpoint["sequence"] != previous["pending_sequence"]
                or checkpoint["state_digest"] != previous["pending_state_digest"]
                or checkpoint["previous"] != previous["pending_previous"]):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
        if digest == previous["current_checkpoint_digest"] and previous["pending_checkpoint_digest"] is not None:
            if pending is None or p.digest(pending) != previous["pending_checkpoint_digest"]:
                raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
    elif (checkpoint["schema_version"] != anchor.MIGRATION_VERSION or digest != migration_digest
          or checkpoint["sequence"] != receipt["sequence"]
          or checkpoint["state_digest"] != receipt["state_digest"]
          or checkpoint["previous"] != receipt["previous"]):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_REQUIRED")
    if pending is not None and (pending["workspace"] != checkpoint["workspace"]
            or pending["previous"] != digest or pending["sequence"] != checkpoint["sequence"] + 1):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
    body = _lineage_body(receipt, checkpoint, pending,
                         migration_checkpoint_digest=migration_digest)
    p.validate_schema("p4-migration-lineage", body)
    value = store.seal(body)
    if exists(store.domain, MIGRATION_LINEAGE):
        _replace_record(store.domain, MIGRATION_LINEAGE, value)
    else:
        atomic_record(store.domain, MIGRATION_LINEAGE, value)
    if _read_migration_lineage(store) != body:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")


def _finalize_migration_lineage(store, client, state, candidate):
    current, origin = client.current(state, with_origin=True)
    if current != candidate:
        raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
    _require_migration_receipt(store, state, current, client.key, origin=origin)


def _commit_anchor(store, client, state, candidate):
    result = client.commit(state, candidate)
    _finalize_migration_lineage(store, client, state, candidate)
    return result


def _reconcile_anchor(store, client, state, intent, candidate, view):
    if (candidate is None or candidate["state"] != state
            or intent != "reconcile-anchor:" + p.digest(candidate)):
        raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
    current, origin = view["current"], view["migration_origin"]
    if view["pending"] is not None and origin is not None:
        # A lost prepare acknowledgement may precede local pointer publication.
        # Only the independently retained exact predecessor can repair it.
        _require_migration_receipt(store, current["state"], current, client.key, origin=origin)
        _write_migration_lineage(store, current, pending=candidate)
    else:
        _require_migration_receipt(store, state, candidate, client.key, origin=origin)
    result = client.reconcile(state, intent)
    _finalize_migration_lineage(store, client, state, candidate)
    return result


def _migration_receipt_body(state, checkpoint):
    return {"schema_version": "pocketlab-lite.p4-migration-reconciliation/v1",
            "workspace": state["workspace"], "state_digest": p.digest(state),
            "checkpoint_digest": p.digest(checkpoint), "sequence": checkpoint["sequence"],
            "previous": checkpoint["previous"], "last_record": (
                checkpoint["state"]["trust"]["head"] if checkpoint["scope"] == "trust"
                else checkpoint["state"]["scopes"][checkpoint["scope"]]["head"]),
            "review_digest": checkpoint["migration_review_digest"],
            "history_digest": checkpoint["migration_history_digest"],
            "source_head": checkpoint["migration_source_head"],
            "source_tree": checkpoint["migration_source_tree"],
            "disposition": "reconciled", "execution_authorization": False}


def _migration_intent_body(review, key, associations):
    body = review["body"]
    return {"schema_version": "pocketlab-lite.p4-migration-intent/v1",
            "workspace": body["workspace"], "state_digest": body["state_digest"],
            "history_digest": body["history_digest"], "review_digest": p.digest(review),
            "source_head": body["source_head"], "source_tree": body["source_tree"],
            "reviewed_at": body["reviewed_at"], "anchor_key_id": hashlib.sha256(_hex(key, 64)).hexdigest(),
            "association_set_digest": p.digest(associations),
            "disposition": "pending-external-import", "execution_authorization": False}


def _require_migration_intent(store, state, checkpoint, key):
    if not exists(store.domain, MIGRATION_INTENT):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_INTENT_REQUIRED")
    value = store.unseal(record(store.domain, MIGRATION_INTENT))
    p.validate_schema("p4-migration-intent", value)
    expected = {"schema_version": "pocketlab-lite.p4-migration-intent/v1",
                "workspace": state["workspace"], "state_digest": p.digest(state),
                "history_digest": checkpoint["migration_history_digest"],
                "review_digest": checkpoint["migration_review_digest"],
                "source_head": checkpoint["migration_source_head"],
                "source_tree": checkpoint["migration_source_tree"],
                "reviewed_at": value.get("reviewed_at"),
                "anchor_key_id": hashlib.sha256(_hex(key, 64)).hexdigest(),
                "association_set_digest": p.digest(_association_set(store, None)),
                "disposition": "pending-external-import", "execution_authorization": False}
    if value != expected or p.instant(value["reviewed_at"]) > p.instant(checkpoint["at"]):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_INTENT_CHANGED")
    return value


def _require_migration_receipt(store, state, checkpoint, key, *, origin, read_only=False):
    # The external nonce-bound view distinguishes a never-migrated workspace
    # from one whose local receipt or entire lineage was deleted.
    local_records = any(exists(store.domain, name) for name in
                        (MIGRATION_RECEIPT, MIGRATION_LINEAGE, MIGRATION_INTENT, HISTORICAL_ASSOCIATIONS))
    if origin is None:
        if local_records or checkpoint is not None and checkpoint["schema_version"] == anchor.MIGRATION_VERSION:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_REQUIRED")
        return None
    if checkpoint is None:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_REQUIRED")
    if checkpoint["schema_version"] == anchor.MIGRATION_VERSION:
        if origin != p.digest(checkpoint):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
        receipt = _migration_receipt(store)
        if receipt is None:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED")
        expected = _migration_receipt_body(state, checkpoint)
        if receipt.get("schema_version") == "pocketlab-lite.p4-migration-reconciliation/v2":
            pending = _require_migration_intent(store, state, checkpoint, key)
            expected.update(schema_version="pocketlab-lite.p4-migration-reconciliation/v2",
                            intent_digest=p.digest(pending))
        elif exists(store.domain, MIGRATION_INTENT) or exists(store.domain, HISTORICAL_ASSOCIATIONS):
            # Do not accept a pre-intent receipt for an association-aware import.
            raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED")
        if receipt != expected:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED")
        return receipt
    receipt = _migration_receipt(store)
    if receipt is None:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED")
    if (receipt["checkpoint_digest"] != origin or receipt["workspace"] != checkpoint["workspace"]
            or checkpoint["sequence"] <= receipt["sequence"]):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
    if receipt["schema_version"] == "pocketlab-lite.p4-migration-reconciliation/v2":
        if not exists(store.domain, MIGRATION_INTENT):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_INTENT_REQUIRED")
        intent = store.unseal(record(store.domain, MIGRATION_INTENT))
        p.validate_schema("p4-migration-intent", intent)
        if (p.digest(intent) != receipt["intent_digest"]
                or any(intent[k] != receipt[k] for k in
                       ("workspace", "state_digest", "review_digest", "history_digest", "source_head", "source_tree"))
                or intent["anchor_key_id"] != hashlib.sha256(_hex(key, 64)).hexdigest()
                or intent["association_set_digest"] != p.digest(_association_set(store, None))):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_INTENT_CHANGED")
    elif exists(store.domain, MIGRATION_INTENT) or exists(store.domain, HISTORICAL_ASSOCIATIONS):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED")
    lineage = _read_migration_lineage(store)
    digest = p.digest(checkpoint)
    if lineage["pending_checkpoint_digest"] == digest:
        # External commit succeeded but local progress publication was lost.
        # Promote only the exact observed checkpoint; all other values block.
        if (lineage["pending_sequence"] != checkpoint["sequence"]
                or lineage["pending_state_digest"] != checkpoint["state_digest"]
                or lineage["pending_previous"] != checkpoint["previous"]):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_CHANGED")
        if read_only:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED")
        _write_migration_lineage(store, checkpoint)
        lineage = _read_migration_lineage(store)
    if (lineage["current_checkpoint_digest"] != digest
            or lineage["current_sequence"] != checkpoint["sequence"]
            or lineage["current_state_digest"] != checkpoint["state_digest"]
            or lineage["current_previous"] != checkpoint["previous"]):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_CONTINUITY_REQUIRED")
    return receipt


def _current_anchor(store, root, at, *, read_only=False):
    state = _anchor_state(store, root)
    client = anchor.client_for(root)
    checkpoint, origin = client.current(state, at, with_origin=True)
    _require_migration_receipt(store, state, checkpoint, client.key, origin=origin, read_only=read_only)
    return checkpoint


def current_proof(store, root, at=None, *, read_only=True):
    """Return a fresh, invocation-bound external anchor observation.

    A signed checkpoint is historical evidence until an external read is made
    for this invocation and its age is within the canonical policy window.
    This helper is intentionally read-only by default: a missing or interrupted
    migration raises instead of repairing local lineage as a side effect of a
    package, accounting or status read.
    """
    checked_at = p.utc(at or now_utc())
    checkpoint = _current_anchor(store, root, checked_at, read_only=read_only)
    policy = p.load_json(p.CONTRACT / "policy.json")
    freshness = policy["evidence_max_age_seconds"]
    observed_at = checkpoint["at"]
    age = (p.instant(checked_at) - p.instant(observed_at)).total_seconds()
    if age < 0:
        raise p.PolicyError("P4_CURRENT_PROOF_FUTURE_DATED")
    if age > freshness:
        raise p.PolicyError("P4_CURRENT_PROOF_STALE")
    proof = {
        "schema_version": "pocketlab-lite.p4-current-external-proof/v1",
        "workspace": checkpoint["workspace"],
        "anchor_digest": p.digest(checkpoint),
        "state_digest": checkpoint["state_digest"],
        "observed_at": observed_at,
        "checked_at": checked_at,
        "freshness_seconds": int(age),
        "trust_generation": checkpoint["trust_generation"],
        "invocation_digest": p.digest({
            "workspace": checkpoint["workspace"], "checked_at": checked_at,
            "anchor_digest": p.digest(checkpoint),
        }),
        "execution_authorization": False,
    }
    p.validate_schema("p4-current-external-proof", proof)
    return proof


def anchor_status(store, root):
    state = _anchor_state(store, root)
    client = anchor.client_for(root)
    view = client.request(state["workspace"], "read")
    current, pending = view["current"], view["pending"]
    reconciliation_pending = False
    try:
        _require_migration_receipt(store, state, current, client.key,
                                   origin=view["migration_origin"], read_only=True)
    except (OSError, p.PolicyError, ValueError, KeyError, TypeError):
        reconciliation_pending = True
    reconciliation_pending = reconciliation_pending or (exists(store.domain, MIGRATION_INTENT) and current is None)
    return {"state_digest": p.digest(state),
            "checkpoint_digest": p.digest(current) if current else None,
            "pending_digest": p.digest(pending) if pending else None,
            "state": ("owner_review_required" if pending or reconciliation_pending or (current and current["state"] != state)
                      else "anchored" if current else "bootstrap_required" if not state["trust"] else "owner_review_required"),
            "execution_authorization": False}


def _association_set(store, root):
    if not exists(store.domain, HISTORICAL_ASSOCIATIONS):
        return []
    value = store.unseal(record(store.domain, HISTORICAL_ASSOCIATIONS))
    p.validate_schema("p4-historical-source-associations", value)
    return value["associations"]


def _historical_association(root, event, scope, association, key, *, supporting_bundle=None):
    """Verify a scoped independently reviewed source addition, not a new grant."""
    p.validate_schema("p4-historical-source-association", association)
    row = association["body"]
    evidence = event["evidence"]
    body, binding = evidence["body"], evidence["body"]["binding"]
    expected = {"event_digest": p.digest(event), "evidence_digest": p.digest(evidence),
                "scope": scope, "binding": binding, "qualifier_key_id": body["key_id"],
                "event_at": event["at"], "manifest_digest": body["manifest_digest"],
                "scenario_evidence_digests": [entry["evidence_digest"] for entry in body["scenarios"]],
                "review_key_id": hashlib.sha256(_hex(key, 64)).hexdigest()}
    if (any(row[k] != value for k, value in expected.items())
            or p.instant(row["reviewed_at"]) < p.instant(event["at"])
            or len(row["source_head"]) != len(row["source_tree"])
            or row["supporting_evidence_digests"] != sorted(set(row["supporting_evidence_digests"]))):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_CHANGED")
    if body["schema_version"] == case_evidence.VERSION and (
            row["source_head"], row["source_tree"]) != (body["source_head"], body["source_tree"]):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_CHANGED")
    _verify_signature(key, association["signature"], row,
                      failure="P4_ANCHOR_HISTORICAL_ASSOCIATION_SIGNATURE_INVALID")
    source = {**body, "source_head": row["source_head"], "source_tree": row["source_tree"]}
    case_evidence.validate_historical_schema(root, source, "p4-qualification-evidence", evidence)
    case_evidence.validate_historical_schema(root, source, "p4-activation-event", event)
    if (p.digest(case_evidence.historical_contract(root, source, "policy.json")) != binding["policy_digest"]
            or p.digest(case_evidence.historical_contract(root, source, "producer-registry.json")) != binding["registry_digest"]
            or case_evidence.historical_schema_digest(root, source) != binding["contract_digest"]):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_CONTRACT_CHANGED")
    reconstructed = case_evidence.historical_implementation_binding(root, source)
    if any(binding[k] != value for k, value in reconstructed.items()):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_IMPLEMENTATION_CHANGED")
    # A declaration is not evidence readback. The original v2 case bundle
    # has a repository-defined, source-bound verifier. V1 digest-only records
    # remain readable for already-fenced recovery, not a new imported grant.
    if body["schema_version"] != case_evidence.VERSION:
        raise p.PolicyError("P4_ANCHOR_LEGACY_SUPPORTING_EVIDENCE_UNSUPPORTED")
    if (not isinstance(supporting_bundle, dict)
            or len(p.canonical(supporting_bundle)) >= case_evidence.MAX_BUNDLE
            or row["supporting_evidence_digests"] != [p.digest(supporting_bundle)]):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_SUPPORTING_EVIDENCE_CHANGED")
    return source


def record_historical_associations(store, root, value, intent, at):
    store.require_clear()
    p.validate_schema("p4-historical-source-associations", value)
    if intent != "associate-history:" + p.digest(value):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_INTENT_REQUIRED")
    state, _ = historical_manifest(store, root, associations=value["associations"])
    client = anchor.client_for(root)
    view = client.request(state["workspace"], "read")
    if any(p.instant(row["body"]["reviewed_at"]) > p.instant(at) for row in value["associations"]):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_FUTURE")
    if exists(store.domain, HISTORICAL_ASSOCIATIONS):
        if store.unseal(record(store.domain, HISTORICAL_ASSOCIATIONS)) != value:
            raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_CHANGED")
    else:
        if view["current"] is not None or view["pending"] is not None or exists(store.domain, MIGRATION_INTENT):
            raise p.PolicyError("P4_ANCHOR_MIGRATION_NONEMPTY")
        atomic_record(store.domain, HISTORICAL_ASSOCIATIONS, store.seal(value))
    return {"association_digest": p.digest(value), "execution_authorization": False}


def historical_manifest(store, root, *, associations=None):
    """Collect exact historical identities, consuming reviewed associations only."""
    selected = _association_set(store, root) if associations is None else associations
    ids = [row["body"]["event_digest"] for row in selected]
    if len(ids) > 64 or ids != sorted(set(ids)):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_SET_INVALID")
    by_event = dict(zip(ids, selected))
    consumed = set()
    key = anchor.client_for(root).key if selected else None
    state = _anchor_state(store, root)
    if state["trust"] is None:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_REQUIRED")
    initial, rotations = _trust_history(store, root)
    history = {"schema_version": "pocketlab-lite.p4-migration-history/v1",
               "workspace": state["workspace"], "initial_trust_digest": p.digest(initial),
               "initial_key_id": initial["key_id"], "rotations": [], "scopes": []}
    for event in rotations:
        body = event["body"]
        history["rotations"].append({**{key: body[key] for key in
            ("sequence", "previous", "old_key_id", "new_key_id", "at")}, "digest": p.digest(event)})
    total = 0
    for producer in sorted(profiles.REAL_PRODUCERS):
        for artifact_class in sorted(profiles.classes_for(producer)):
            for capability in (None, *sorted(scopes_for(artifact_class))):
                events = _events(store, producer, capability, artifact_class)
                if not events:
                    continue
                rows = []
                for event in events:
                    total += 1
                    if total > 64:
                        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_LIMIT")
                    row = {**{key: event[key] for key in ("sequence", "previous", "transition", "at")},
                           "digest": p.digest(event), "evidence": None}
                    if event["evidence"] is not None:
                        evidence = event["evidence"]
                        body = evidence["body"]
                        expected = body["binding"]
                        association = by_event.get(row["digest"])
                        if expected["workspace"] != state["workspace"]:
                            raise p.PolicyError("P4_ANCHOR_HISTORICAL_CONTRACT_CHANGED")
                        bundle = (case_evidence.load_bundle(store, evidence, historical=True)
                                  if body["schema_version"] == case_evidence.VERSION else None)
                        if association is not None:
                            source = _historical_association(root, event,
                                _anchor_scope(producer, artifact_class, capability), association, key,
                                supporting_bundle=bundle)
                            consumed.add(row["digest"])
                        else:
                            if body["schema_version"] != case_evidence.VERSION:
                                raise p.PolicyError("P4_ANCHOR_LEGACY_SOURCE_REVIEW_REQUIRED")
                            source = body
                            if (p.digest(case_evidence.historical_contract(root, source, "policy.json")) != expected["policy_digest"]
                                    or p.digest(case_evidence.historical_contract(root, source, "producer-registry.json")) != expected["registry_digest"]
                                    or case_evidence.historical_schema_digest(root, source) != expected["contract_digest"]):
                                raise p.PolicyError("P4_ANCHOR_HISTORICAL_CONTRACT_CHANGED")
                            reconstructed = case_evidence.historical_implementation_binding(root, source)
                            if any(expected[k] != value for k, value in reconstructed.items()):
                                raise p.PolicyError("P4_ANCHOR_HISTORICAL_IMPLEMENTATION_CHANGED")
                        case_evidence.validate_historical_schema(root, source, "p4-activation-event", event)
                        verify(store, root, evidence, expected, event["at"], historical=True, case_bundle=bundle)
                        row["evidence"] = {**{field: source[field] for field in
                            ("source_head", "source_tree", "key_id")}, "digest": p.digest(evidence),
                            "binding_digest": p.digest(expected), "contract_digest": expected["contract_digest"]}
                        if association is not None:
                            row["evidence"]["association_digest"] = p.digest(association)
                    rows.append(row)
                history["scopes"].append({"scope": _anchor_scope(producer, artifact_class, capability),
                                          "events": rows})
    if consumed != set(ids):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_SET_INVALID")
    history["scopes"].sort(key=lambda row: row["scope"])
    anchor.verify_migration_history(history, state)
    if len(p.canonical(history)) > 48 * 1024 or _anchor_state(store, root) != state:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_HISTORY_CHANGED_OR_LIMIT")
    return state, history


def migration_candidate(store, root):
    """Read-only exact historical review input, never an activation grant."""
    state, history = historical_manifest(store, root)
    view = anchor.client_for(root).request(state["workspace"], "read")
    if view["current"] is not None or view["pending"] is not None:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_NONEMPTY")
    head, tree = case_evidence.source_identity(root)
    return {"schema_version": "pocketlab-lite.p4-anchor-migration-review/v2",
            "workspace": state["workspace"], "state": state, "state_digest": p.digest(state),
            "history": history, "history_digest": p.digest(history),
            "source_head": head, "source_tree": tree,
            "independent_history_review_required": True, "execution_authorization": False}


def record_migration_intent(store, root, review, intent, at):
    """Persist exact independently signed review before offline anchor import.

    This is local progress evidence, never external authority. The offline
    administrator still owns import; a different review cannot overwrite intent.
    """
    store.require_clear()
    p.validate_schema("p4-anchor-migration-review", review)
    body = review["body"]
    if intent != "record-migration-intent:" + p.digest(review):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
    client = anchor.client_for(root)
    _verify_signature(client.key, review["signature"], body,
                      failure="P4_ANCHOR_MIGRATION_REVIEW_INVALID")
    associations = _association_set(store, root)
    if any(p.instant(row["body"]["reviewed_at"]) > p.instant(body["reviewed_at"]) for row in associations):
        raise p.PolicyError("P4_ANCHOR_HISTORICAL_ASSOCIATION_FUTURE")
    expected = _migration_intent_body(review, client.key, associations)
    p.validate_schema("p4-migration-intent", expected)
    state, history = historical_manifest(store, root)
    head, tree = case_evidence.source_identity(root)
    if (body["schema_version"] != "pocketlab-lite.p4-anchor-migration-review/v2"
            or body["workspace"] != state["workspace"] or body["state"] != state
            or body["state_digest"] != p.digest(state) or body["history"] != history
            or body["history_digest"] != p.digest(history)
            or (body["source_head"], body["source_tree"]) != (head, tree)):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
    view = client.request(state["workspace"], "read")
    if exists(store.domain, MIGRATION_INTENT):
        if store.unseal(record(store.domain, MIGRATION_INTENT)) != expected:
            raise p.PolicyError("P4_ANCHOR_MIGRATION_INTENT_CHANGED")
        if view["pending"] is not None:
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        if view["current"] is not None:
            current = view["current"]
            if current["schema_version"] != anchor.MIGRATION_VERSION or current["state"] != state:
                raise p.PolicyError("P4_ANCHOR_MIGRATION_NONEMPTY")
            _require_migration_intent(store, state, current, client.key)
        return {"intent_digest": p.digest(expected), "execution_authorization": False}
    reviewed, now = p.instant(body["reviewed_at"]), p.instant(at)
    if not reviewed <= now or now - reviewed > timedelta(days=1):
        raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_STALE")
    if view["current"] is not None or view["pending"] is not None:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_NONEMPTY")
    # Validate ordered replay shape using the existing authority; do not import.
    anchor.migration_steps(review, at)
    atomic_record(store.domain, MIGRATION_INTENT, store.seal(expected))
    try:
        persisted = store.unseal(record(store.domain, MIGRATION_INTENT))
    except (OSError, p.PolicyError, ValueError, TypeError, KeyError) as exc:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_INTENT_DURABILITY_UNCERTAIN") from exc
    if persisted != expected:
        raise p.PolicyError("P4_ANCHOR_MIGRATION_INTENT_DURABILITY_UNCERTAIN")
    return {"intent_digest": p.digest(expected), "execution_authorization": False}


def reconcile_anchor(store, root, intent):
    state = _anchor_state(store, root)
    client = anchor.client_for(root)
    view = client.request(state["workspace"], "read")
    current = view["current"]
    if current is not None and current["schema_version"] == anchor.MIGRATION_VERSION and view["pending"] is None:
        if (intent != "reconcile-anchor:" + p.digest(current)
                or current["state"] != state or current["state_digest"] != p.digest(state)):
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        expected = _migration_receipt_body(state, current)
        if exists(store.domain, MIGRATION_RECEIPT):
            expected = _require_migration_receipt(store, state, current, client.key, origin=view["migration_origin"])
        else:
            pending = _require_migration_intent(store, state, current, client.key)
            expected.update(schema_version="pocketlab-lite.p4-migration-reconciliation/v2",
                            intent_digest=p.digest(pending))
            head, tree = case_evidence.source_identity(root)
            verified, history = historical_manifest(store, root)
            if ((head, tree) != (expected["source_head"], expected["source_tree"])
                    or verified != state or p.digest(history) != expected["history_digest"]):
                raise p.PolicyError("P4_ANCHOR_MIGRATION_REVIEW_INVALID")
            # Check independent state again before sealing the terminal local
            # record. Lost responses/local writes can be retried exactly.
            if client.current(state) != current:
                raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
            atomic_record(store.domain, MIGRATION_RECEIPT, store.seal(expected))
        if client.current(state, with_origin=True) != (current, p.digest(current)):
            raise p.PolicyError("P4_ANCHOR_OWNER_REVIEW_REQUIRED")
        # Publish the durable lineage pointer together with the terminal local
        # receipt. A later ordinary checkpoint must remain bound to this exact
        # migration even after the external service has advanced its head.
        _write_migration_lineage(store, current)
        return {"checkpoint_digest": p.digest(current), "migration_reconciliation": p.digest(expected),
                "execution_authorization": False}
    candidate = view["pending"] or current
    return {"checkpoint_digest": _reconcile_anchor(store, client, state, intent, candidate, view),
            "execution_authorization": False}


def _append(store, root, producer, events, transition, at, evidence, target, *, capability=None, artifact_class=SUMMARY_CLASS):
    if len(events) >= MAX_EVENTS:
        raise p.PolicyError("P4_ACTIVATION_HISTORY_LIMIT")
    if events and p.instant(at) < p.instant(events[-1]["at"]):
        raise p.PolicyError("P4_ACTIVATION_CLOCK_REGRESSED")
    body = {"schema_version": VERSION, "producer_id": producer,
            "sequence": len(events) + 1, "transition": transition,
            "previous": p.digest(events[-1]) if events else None,
            "target": target, "at": p.utc(at), "evidence": evidence}
    p.validate_schema("p4-activation-event", body)
    client, candidate = _prepare_anchor(store, root, _anchor_scope(producer, artifact_class, capability),
                                         p.digest(body), body["previous"], transition, at)
    with relative_dir(store.domain, _namespace(producer, capability, artifact_class), create=True, private=True) as fd:
        atomic_record(fd, f"{body['sequence']:03d}.json", store.seal(body), limit=MAX_EVIDENCE + 4096)
    _commit_anchor(store, client, _anchor_state(store, root), candidate)
    return p.digest(body)


def activate(store, root, producer, evidence, expected, intent, at, *, previous=None, capability=None, case_bundle=None):
    store.require_clear()
    artifact_class = expected["artifact_class"]
    label = scope_label(producer, capability, artifact_class)
    if expected["capabilities"] != expected_scope(capability):
        raise p.PolicyError("P4_ACTIVATION_SCOPE_CHANGED")
    # A scoped ledger must never fall back to an older broad grant. Migration
    # requires explicit revocation of the legacy bundle before scoped activation.
    if capability is None and scoped_mode(store, producer, artifact_class):
        raise p.PolicyError("P4_SCOPED_ACTIVATION_REQUIRED")
    if capability is not None:
        legacy = _events(store, producer, artifact_class=artifact_class)
        if legacy and legacy[-1]["transition"] != "revoked":
            raise p.PolicyError("P4_LEGACY_ACTIVATION_REVOCATION_REQUIRED")
    evidence_id = verify(store, root, evidence, expected, at, case_bundle=case_bundle)
    required = case_evidence.required_cases(expected, case_evidence.load_catalog())
    if any(case_evidence.lifecycle_lane(case) is not None for case in required.values()):
        bundle = case_bundle if case_bundle is not None else case_evidence.load_bundle(store, evidence)
        if assurance.requires_enhanced(required.values()):
            _require_operational_accounting(store, root, evidence, bundle, at)
        else:
            _require_standard_assurance(bundle, required)
    events = _events(store, producer, capability, artifact_class)
    latest = p.digest(events[-1]) if events else None
    if previous is None:
        if events or intent != "activate:" + label + ":" + evidence_id:
            raise p.PolicyError("P4_EXPLICIT_ACTIVATION_REQUIRED")
        transition = "activated"
    else:
        if check_id(previous) != latest or intent != "renew:" + label + ":" + previous + ":" + evidence_id:
            raise p.PolicyError("P4_EXPLICIT_RENEWAL_REQUIRED")
        transition = "renewed"
    for event in events:
        old = event["evidence"]
        if old and (p.digest(old) == evidence_id
                    or old["body"]["manifest_digest"] == evidence["body"]["manifest_digest"]
                    or (old["body"].get("qualification_run_id") is not None
                        and old["body"]["qualification_run_id"] == evidence["body"].get("qualification_run_id"))):
            raise p.PolicyError("P4_QUALIFICATION_EVIDENCE_REPLAY")
    if events and p.instant(evidence["body"]["issued_at"]) <= p.instant(events[-1]["at"]):
        raise p.PolicyError("P4_REQUALIFICATION_REQUIRED")
    if case_bundle is not None:
        case_evidence.publish_bundle(store, evidence, case_bundle)
    with relative_dir(store.domain, "restores", create=True, private=True):
        pass
    return {"activation_id": _append(store, root, producer, events, transition, at, evidence, latest, capability=capability, artifact_class=artifact_class),
            "qualification": "signature_verified", "execution_authorization": False}


def revoke(store, root, producer, activation_id, intent, at, *, capability=None, artifact_class=SUMMARY_CLASS):
    # Preserve any unresolved fence; revocation forbids new work, not recovery.
    events = _events(store, producer, capability, artifact_class)
    if (not events or events[-1]["transition"] == "revoked"
            or check_id(activation_id) != p.digest(events[-1])
            or intent != "revoke:" + scope_label(producer, capability, artifact_class) + ":" + activation_id):
        raise p.PolicyError("P4_EXPLICIT_REVOCATION_REQUIRED")
    event_id = _append(store, root, producer, events, "revoked", at, None, activation_id, capability=capability, artifact_class=artifact_class)
    return {"revoked": True, "event_id": event_id, "execution_authorization": False}


def admit(store, root, producer, expected, at, *, capability=None):
    artifact_class = expected["artifact_class"]
    if capability is None and scoped_mode(store, producer, artifact_class):
        raise p.PolicyError("P4_SCOPED_ACTIVATION_REQUIRED")
    events = _events(store, producer, capability, artifact_class)
    if not events or events[-1]["transition"] == "revoked":
        raise p.PolicyError("P4_PRODUCER_ACTIVATION_REQUIRED")
    event = events[-1]
    if p.instant(at) < p.instant(event["at"]):
        raise p.PolicyError("P4_ACTIVATION_FUTURE")
    _current_anchor(store, root, at, read_only=True)
    verify(store, root, event["evidence"], expected, at)
    return p.digest(event)


def historical_admission(store, root, producer, expected, activation_id, approved_at, *, capability=None):
    """Verify the historical generation at the original authenticated approval."""
    events = _events(store, producer, capability, expected["artifact_class"])
    for index, event in enumerate(events):
        if p.digest(event) != activation_id:
            continue
        if event["transition"] not in {"activated", "renewed"} or p.instant(approved_at) < p.instant(event["at"]):
            raise p.PolicyError("P4_RECOVERY_ACTIVATION_INVALID")
        if index + 1 < len(events) and p.instant(events[index + 1]["at"]) <= p.instant(approved_at):
            raise p.PolicyError("P4_RECOVERY_ACTIVATION_INVALID")
        _current_anchor(store, root, now_utc(), read_only=True)
        verify(store, root, event["evidence"], expected, approved_at, historical=True)
        return activation_id
    raise p.PolicyError("P4_RECOVERY_ACTIVATION_INVALID")


def status(store, root, producer, expected, at, *, capability=None):
    events = _events(store, producer, capability, expected["artifact_class"])
    result = {"producer_id": producer, "state": "inactive", "latest_event_id": None,
              "event_count": len(events), "capability": capability, "execution_authorization": False}
    if not events:
        return result
    result["latest_event_id"] = p.digest(events[-1])
    if events[-1]["transition"] == "revoked":
        result["state"] = "revoked"
        return result
    try:
        admit(store, root, producer, expected, at, capability=capability)
    except p.PolicyError as exc:
        result["state"] = "invalid_or_expired"
        result["reason"] = str(exc)
    else:
        result["state"] = "active"
    return result
