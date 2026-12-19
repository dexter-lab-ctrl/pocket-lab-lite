"""Coordinated cutover through the existing native and runtime owners.

The default path remains an offline rehearsal.  A second, explicitly armed
path runs the same transaction against a disposable, run-owned FastAPI/worker/
OPA/Caddy/SQLite runtime.  It is never enabled by a normal environment or by
the frontend, and every mutable path must remain below the qualification root.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import time
from urllib.parse import urlsplit
from urllib.request import urlopen


def _runtime():
    # The already-installed controller supplies its own runtime; never import
    # code from the newly extracted source archive.
    import sys
    from scripts.dev.lite import backend_runtime_promotion as native
    sys.path.insert(0,str(native.RUNTIME_SOURCE))
    from api_fastapi.services import lite_lifecycle_release_execution as execution
    from api_fastapi.services import lite_release_trust_runtime as trust
    from api_fastapi.services import lite_release_coordinated_preflight as preflight
    from api_fastapi.services import lite_release_package as package
    from api_fastapi.services import qualification_context as qualification
    from api_fastapi.db.connection import database_path, read_connection
    return native,execution,trust,preflight,package,qualification,database_path,read_connection


def _tree_digest(root, native):
    rows = []
    size = 0
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise native.PromotionError("coordinated_tree_unsafe","Unexpected staged file type.")
        if path.is_file():
            size += path.stat().st_size
            if size>512*1024*1024 or len(rows)>=12000:
                raise native.PromotionError("coordinated_tree_limit","Staged tree exceeded its bound.")
            rows.append({"path":path.relative_to(root).as_posix(),"sha256":native._sha256(path)})
    return native._sha256_bytes(native._canonical(rows))


def _staged_policy_is_valid(stage_root, revision):
    """Verify the already-admitted policy stage before activating its pointer.

    Policy lifecycle revisions are derived from the canonical manifest stored
    with the durable policy revision.  The bootstrap shell helper has a
    separate source-tree staging command whose digest is intentionally not
    that lifecycle identity.  Live promotion must therefore consume the
    existing admitted stage and verify its complete manifest, rather than
    restaging repository bytes and comparing unlike revision algorithms.
    """
    import re

    if not isinstance(revision, str) or not re.fullmatch(r"[A-Za-z0-9._-]{8,80}", revision):
        return False
    try:
        root = Path(stage_root).expanduser().resolve(strict=True)
        stage_entry = root / revision
        if stage_entry.is_symlink() or not stage_entry.is_dir():
            return False
        stage = stage_entry.resolve(strict=True)
        if stage.parent != root or not stage.is_dir():
            return False
        manifest = json.loads((stage / "manifest.json").read_text(encoding="utf-8"))
        rows = manifest.get("files")
        if manifest.get("revision") != revision or not isinstance(rows, list) or not rows:
            return False
        seen = set()
        for item in rows:
            if not isinstance(item, dict):
                return False
            relative = item.get("path")
            expected = item.get("sha256")
            if (not isinstance(relative, str) or not relative or relative in seen
                    or Path(relative).is_absolute() or ".." in Path(relative).parts
                    or not isinstance(expected, str) or not re.fullmatch(r"[a-f0-9]{64}", expected)):
                return False
            seen.add(relative)
            entry = stage / relative
            if entry.is_symlink():
                return False
            for parent in entry.parents:
                if parent == stage:
                    break
                if parent.is_symlink():
                    return False
            path = entry.resolve(strict=True)
            try:
                path.relative_to(stage)
            except ValueError:
                return False
            if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
                return False
        candidate_hash = hashlib.sha256(
            json.dumps(rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return (candidate_hash == manifest.get("candidate_hash")
                and (stage / "revision.txt").read_text(encoding="utf-8").strip() == revision)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return False


def _workspace(execution,qualification,grant_id):
    execution.handoff_directory(grant_id)  # fixed validated identifier
    parent = qualification.root()/"coordinated-cutover"
    qualification._resolved_without_symlink_escape(parent,qualification.root())
    parent.mkdir(mode=0o700,exist_ok=True)
    if parent.stat().st_mode & 0o077:
        raise PermissionError("unsafe_coordinated_workspace")
    return parent/grant_id


def _contained(path, root, *, label):
    candidate = Path(path).expanduser().resolve(strict=False)
    base = Path(root).expanduser().resolve(strict=True)
    if candidate == base:
        raise PermissionError(f"{label}_root_not_allowed")
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise PermissionError(f"{label}_outside_qualification_root") from exc
    return candidate


def _sanitize_owner_output(value, root):
    """Keep bounded runtime-owner diagnostics without persisting secrets."""
    lines = []
    for raw in str(value or "").splitlines()[-16:]:
        line = raw.replace(str(root), "<qualification-root>").replace(str(Path(__file__).resolve().parents[3]), "<repository-root>").strip()
        lowered = line.casefold()
        if any(marker in lowered for marker in ("password", "token", "secret", "cookie", "private key", "authorization:")):
            continue
        if line:
            lines.append(line[:240])
    return lines


def _runtime_owner_exception_details(exc, root):
    """Return bounded diagnostics for an unstructured owner exception."""
    return {
        "reason_code": "runtime_owner_exception",
        "exception_type": type(exc).__name__[:120],
        "exception_message": _sanitize_owner_output(str(exc), root),
        "sanitized": True,
    }


def _coordinated_generation(scope):
    """Derive the exact generation identifier used by every live owner.

    The live cutover path writes this identifier into the active pointer and
    the generation manifest.  Keep its construction explicit so an observed
    candidate can never reach pointer activation with an incomplete identity.
    """
    source_commit = str(scope.get("source_commit") or "")
    frontend_sha256 = str(scope.get("frontend_sha256") or "")
    if len(source_commit) != 40 or len(frontend_sha256) != 64:
        raise PermissionError("coordinated_generation_unproved")
    return f"backend-{source_commit[:12]}-{frontend_sha256[:12]}"


_QUALIFICATION_INTERRUPT_PHASES = frozenset({
    "checkpointed",
    "database_staged",
    "cutover_started",
    "pointer_and_database_promoted",
})


def _qualification_interrupt_after(native, phase: str) -> None:
    """Stop one isolated live run after a durable phase when requested.

    This is a deterministic fault-injection hook for qualification only.  It
    deliberately raises after the phase journal has been flushed, so the
    existing startup reconciliation and recovery owners consume the same
    durable state as an interrupted process.  No normal or production path
    can enable it, and an unknown phase is rejected rather than guessed.
    """
    requested = str(os.environ.get("POCKETLAB_QUALIFICATION_INTERRUPT_AFTER") or "").strip()
    if not requested:
        return
    if os.environ.get("POCKETLAB_COORDINATED_LIVE_QUALIFICATION") != "1":
        raise native.PromotionError(
            "qualification_interrupt_not_isolated",
            "Qualification interruption is available only for the isolated live lane.",
        )
    if requested not in _QUALIFICATION_INTERRUPT_PHASES:
        raise native.PromotionError(
            "qualification_interrupt_phase_invalid",
            "The requested qualification interruption phase is unsupported.",
        )
    if requested == phase:
        raise native.PromotionError(
            "qualification_interrupted",
            f"Qualification process interrupted after durable phase {phase}.",
        )


def _loopback_url(value, *, label):
    parsed = urlsplit(str(value or ""))
    if (parsed.scheme != "http" or parsed.hostname != "127.0.0.1"
            or parsed.username or parsed.password or parsed.path not in {"", "/"}
            or parsed.query or parsed.fragment or not parsed.port
            or not 1024 <= parsed.port <= 65535):
        raise PermissionError(f"{label}_must_be_loopback")
    return str(value).rstrip("/")


def _live_binding(q, database_path):
    """Validate the independent live-owner gate without guessing defaults."""
    if os.environ.get("POCKETLAB_COORDINATED_LIVE_QUALIFICATION") != "1":
        return None
    if os.environ.get("POCKETLAB_ENVIRONMENT", "").casefold() != "qualification":
        raise PermissionError("coordinated_live_requires_qualification_environment")
    q.assert_safe()
    root = q.root()
    state = _contained(os.environ.get("POCKETLAB_STATE_DIR", ""), root, label="coordinated_state")
    database = _contained(database_path, root, label="coordinated_database")
    pm2_home = _contained(os.environ.get("PM2_HOME", ""), root, label="coordinated_pm2")
    runtime_root = _contained(os.environ.get("POCKETLAB_COORDINATED_RUNTIME_ROOT", ""), root, label="coordinated_runtime")
    caddyfile = _contained(os.environ.get("POCKETLAB_CADDYFILE", ""), root, label="coordinated_caddyfile")
    if not caddyfile.is_file() or caddyfile.is_symlink():
        raise PermissionError("coordinated_caddyfile_unavailable")
    api_url = _loopback_url(os.environ.get("POCKETLAB_COORDINATED_API_URL"), label="coordinated_api")
    proxy_url = _loopback_url(os.environ.get("POCKETLAB_COORDINATED_PROXY_URL"), label="coordinated_proxy")
    opa_url = _loopback_url(os.environ.get("POCKETLAB_OPA_URL"), label="coordinated_opa")
    if urlsplit(opa_url).port == 8181:
        raise PermissionError("coordinated_live_qualification_must_not_use_production_opa_port")
    for path in (state, database, pm2_home, runtime_root):
        if path.is_symlink():
            raise PermissionError("coordinated_live_path_must_not_be_symlink")
    return {"root": root, "state": state, "database": database, "pm2_home": pm2_home,
            "caddyfile": caddyfile,
            "runtime_root": runtime_root, "api_url": api_url, "proxy_url": proxy_url,
            "opa_url": opa_url, "run_id": os.environ["POCKETLAB_QUALIFICATION_RUN_ID"]}


def _copy_regular_tree(source, target):
    source = Path(source)
    target = Path(target)
    if not source.is_dir() or source.is_symlink() or target.exists() or target.is_symlink():
        raise PermissionError("coordinated_runtime_tree_invalid")
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    shutil.copytree(source, target, symlinks=False, copy_function=shutil.copy2)
    for path in target.rglob("*"):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise PermissionError("coordinated_runtime_tree_contains_unsafe_entry")


def _materialize_runtime_tree(source, target):
    """Build the install layout consumed by the checked-in runtime owners."""
    source = Path(source)
    target = Path(target)
    target.mkdir(mode=0o700, exist_ok=False)
    _copy_regular_tree(source / "pocket-lab-final-structure/runtime", target / "runtime")
    _copy_regular_tree(source / "pocket-lab-final-structure/pocket-lab-bootstrap-production-scripts-patched/scripts", target / "bootstrap/scripts")
    _copy_regular_tree(source / "security/policies", target / "security/policies")
    _copy_regular_tree(source / "scripts/dev/lite", target / "scripts/dev/lite")
    return target


def _authenticated_backend_inputs(root, scope, native):
    """Resolve and verify the exact backend artifact for a candidate.

    The coordinated owner must activate the authenticated installable backend
    artifact, not a source-tree copy assembled for the review lane.  Keep the
    package lookup run-owned and re-verify the sidecar at the point of use so
    a prepared package cannot drift between admission and activation.
    """
    qualification_root = Path(root).resolve(strict=True).parent.parent
    package_root = qualification_root / "candidate-package" / "backend-artifact"
    source_commit = str(scope.get("source_commit") or "")
    prefix = f"pocketlab-lite-backend-{source_commit}"
    artifact = package_root / f"{prefix}.zip"
    manifest = package_root / f"{prefix}.manifest.json"
    checksums = package_root / f"{prefix}.checksums.txt"
    for path in (artifact, manifest, checksums):
        if path.is_symlink() or not path.is_file():
            raise native.PromotionError("activation_artifact_missing", "The exact authenticated backend artifact is unavailable.")
        try:
            path.resolve(strict=True).relative_to(qualification_root)
        except ValueError as exc:
            raise native.PromotionError("activation_artifact_scope_invalid", "The authenticated backend artifact escaped the qualification root.") from exc
    verified = native.verify_artifact(artifact, manifest, checksums)
    if verified.get("source_commit") != source_commit:
        raise native.PromotionError("activation_artifact_identity_mismatch", "The authenticated backend artifact is not bound to the admitted candidate.")
    return artifact, manifest, checksums, verified


def _stage_authenticated_backend(root, binding, scope, native, device):
    """Stage the exact verified backend artifact used by live activation."""
    qualification_root = Path(root).resolve(strict=True).parent.parent
    artifact, manifest, checksums, verified = _authenticated_backend_inputs(root, scope, native)
    staged = native.stage_artifact(
        artifact=artifact,
        manifest_path=manifest,
        checksums_path=checksums,
        staging_root=binding["state"] / "backend-runtime",
        expected_device_id=device,
        target_device_id=device,
    )
    release_root = Path(str(staged.get("release_root") or "")).resolve(strict=True)
    try:
        release_root.relative_to(qualification_root)
    except ValueError as exc:
        raise native.PromotionError("activation_release_scope_invalid", "The staged backend release escaped the qualification root.") from exc
    staged_manifest = release_root / "artifact-manifest.json"
    if staged_manifest.is_symlink() or not staged_manifest.is_file():
        raise native.PromotionError("activation_manifest_missing", "The staged backend release manifest is unavailable.")
    try:
        installed = json.loads(staged_manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise native.PromotionError("activation_manifest_invalid", "The staged backend release manifest is invalid.") from exc
    source_commit = str(scope.get("source_commit") or "")
    if (installed.get("source_commit") != source_commit
            or installed.get("artifact_sha256") != verified.get("artifact_sha256")
            or installed.get("payload_sha256") != verified.get("payload_sha256")):
        raise native.PromotionError("activation_manifest_mismatch", "The staged backend release is not bound to the verified artifact.")
    return release_root, verified


def _copy_handoff_asset(directory, name, destination, trust, *, limit=None):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    maximum = limit if limit is not None else trust.MAX_ARTIFACT if name == "dist.zip" else trust.MAX_BYTES
    with trust._open_controlled(directory, name, maximum) as (stream, info):
        with destination.open("xb") as handle:
            total = 0
            while chunk := stream.read(1024 * 1024):
                total += len(chunk)
                if total > info.st_size:
                    raise PermissionError("coordinated_handoff_asset_changed")
                handle.write(chunk)
            handle.flush()
            os.fsync(handle.fileno())
        if total != info.st_size:
            raise PermissionError("coordinated_handoff_asset_changed")
    destination.chmod(0o600)


def prepare(grant_id):
    native,execution,trust,preflight,package,q,database_path,read_connection = _runtime()
    if not execution.gate():
        raise PermissionError("coordinated_qualification_required")
    with native._FileLock(execution.state_root()/"backend-runtime"/"promotion.lock"):
        with read_connection() as conn:
            row,scope = execution.current(conn,grant_id,states=("prepared",))
            receipt = execution._receipt(conn)
        if receipt.get("policy_review",{}).get("state")!="source_unchanged":
            raise PermissionError("coordinated_policy_switch_requires_runtime_owner")
        # Re-read the exact retained assets, and the currently authenticated
        # review; no caller can supply artifact paths or a different schema.
        directory,doc = execution.read_handoff(grant_id,row["handoff_sha256"])
        execution._verify_asset_binding(doc,receipt)
        if doc["scope"]!=scope or doc["binding_sha256"]!=row["binding_sha256"]:
            raise PermissionError("coordinated_handoff_binding_changed")
        root = _workspace(execution,q,grant_id)
        root.mkdir(mode=0o700,exist_ok=False)
        # Bind the independently prepared installable backend artifact into
        # the durable checkpoint before any mutable cutover step.  The
        # lifecycle scope's source-package digest and the installed backend
        # artifact digest are distinct identities and must remain distinct.
        _artifact, _manifest, _checksums, backend_artifact = _authenticated_backend_inputs(root, scope, native)
        deadline = time.monotonic_ns()+240*10**9
        policy = trust._read(directory,trust.FILES["policy_sha256"],trust.MAX_BYTES)
        migrations = trust._read(directory,trust.FILES["migration_inventory_sha256"],trust.MAX_BYTES)
        declaration = package.source_declaration(trust._read(directory,trust.FILES["release_manifest_sha256"],trust.MAX_BYTES),
            source_commit=scope["source_commit"],release_tag=scope["release_tag"])
        with trust._open_controlled(directory,package.SOURCE_ASSET,package.MAX_SOURCE_BYTES) as (stream,_):
            staged = preflight._stage_source(stream,root/"source",declaration=declaration,policy_document=policy,
                migration_document=migrations,deadline_ns=deadline)
        with trust._open_controlled(directory,"dist.zip",trust.MAX_ARTIFACT) as (stream,_):
            frontend = preflight._frontend(stream,root/"frontend",receipt,deadline)
        assets = root / "candidate-assets"
        _copy_handoff_asset(directory, "dist.zip", assets / "dist.zip", trust)
        _copy_handoff_asset(directory, trust.FILES["release_manifest_sha256"],
            assets / "pocketlab-lite-release.json", trust)
        # The release-trust handoff binds the artifact and release manifest
        # independently; checksums.txt is a redundant installer input and is
        # intentionally not part of the handoff asset set.  Derive it only
        # after both bound files have been copied and verified.  This keeps
        # the installer contract complete without accepting an unbound file
        # from the browser-facing review workspace.
        checksums = assets / "checksums.txt"
        checksums.write_text(
            f"{native._sha256(assets / 'dist.zip')}  dist.zip\n"
            f"{native._sha256(assets / 'pocketlab-lite-release.json')}  pocketlab-lite-release.json\n",
            encoding="ascii",
        )
        checksums.chmod(0o600)
        with checksums.open("rb") as handle:
            os.fsync(handle.fileno())
        _copy_handoff_asset(directory, package.SOURCE_ASSET, assets / package.SOURCE_ASSET,
            trust, limit=package.MAX_SOURCE_BYTES)
        checkpoint = root/"checkpoint.sqlite3"
        # The candidate review database is intentionally migrated to the
        # target schema so that it can issue and claim the candidate's
        # execution grant.  It is therefore not a safe SQLite image for
        # restarting the older baseline runtime during recovery.  The
        # controller supplies a separately captured, run-owned baseline
        # image only in the isolated live lane.  Keep the ordinary/offline
        # path unchanged when that input is absent.
        from api_fastapi.db.migrations import discover_migrations
        contract = [{"version":m.version,"name":m.name,"checksum":m.checksum}
                    for m in discover_migrations(root/"source"/package.MIGRATION_PREFIX)]
        if native._target_schema(contract)!=scope["target_schema"]:
            raise PermissionError("coordinated_migration_contract_changed")
        configured_recovery = os.environ.get("POCKETLAB_QUALIFICATION_RECOVERY_DATABASE", "").strip()
        if configured_recovery:
            recovery_source = Path(configured_recovery).expanduser().resolve(strict=True)
            try:
                recovery_source.relative_to(q.root().resolve(strict=True))
            except ValueError as exc:
                raise PermissionError("coordinated_recovery_checkpoint_scope_invalid") from exc
            if recovery_source.is_symlink() or not recovery_source.is_file():
                raise PermissionError("coordinated_recovery_checkpoint_unavailable")
            native._copy_sqlite_backup(recovery_source, checkpoint)
            checkpoint_info = native.validate_database(checkpoint, contract)
            recovery_checkpoint_schema = int(checkpoint_info.get("schema_version") or 0)
            if recovery_checkpoint_schema <= 0 or recovery_checkpoint_schema > int(scope["current_schema"]):
                raise PermissionError("coordinated_recovery_checkpoint_schema_invalid")
            checkpoint_info["source"] = "run_owned_baseline_generation"
        else:
            checkpoint_info = preflight._checkpoint(checkpoint,expected_schema=scope["current_schema"],deadline_ns=deadline)
            recovery_checkpoint_schema = int(scope["current_schema"])
        os.chmod(checkpoint,0o600)
        if configured_recovery:
            validation = native.validate_database(checkpoint,contract)
        else:
            validation = native.validate_database(checkpoint,contract,expected_schema=scope["current_schema"])
        checkpoint_sha = validation["sha256"]
        # Preserve the candidate control database separately.  The live
        # owner uses this exact image to claim/finalize authority; the
        # baseline image above remains the recovery target.
        control_checkpoint = root / "control-checkpoint.sqlite3"
        native._copy_sqlite_backup(database_path(), control_checkpoint)
        control_validation = native.validate_database(control_checkpoint, contract, expected_schema=scope["current_schema"])
        control_checkpoint_sha = control_validation["sha256"]
        # The offline copy is not the running device and cannot revive a
        # grant. Its independently approved checkpoint is the recovery target.
        summary = {"schema_version":1,"grant_id":grant_id,"handoff_sha256":row["handoff_sha256"],
            "scope":scope,"migration_contract":contract,"checkpoint_sha256":checkpoint_sha,
            "recovery_checkpoint_schema": recovery_checkpoint_schema,
            "checkpoint_source": "run_owned_baseline_generation" if configured_recovery else "live_database",
            "control_checkpoint": control_validation,
            "control_checkpoint_sha256": control_checkpoint_sha,
            "backend_artifact":backend_artifact,
            "contract_sha256":native._sha256_bytes(native._canonical(contract)),
            "source_tree_sha256":_tree_digest(root/"source",native),"frontend_tree_sha256":_tree_digest(root/"frontend",native),
            "source_evidence":staged,"frontend_evidence":frontend,"checkpoint":checkpoint_info,
            "derived_checksums_sha256": native._sha256(checksums),
            "mode":"live_qualification" if configured_recovery else "offline_qualification",
            "production_execution":False}
        native._atomic_json(root/"preflight.json",summary,redact=False)
        return {**summary,"status":"checkpoint_ready","preflight_sha256":native._sha256(root/"preflight.json")}


def _pin(native,key,environment_name):
    expected = os.environ.get(environment_name,"")
    if native._safe_digest(expected,label="independent key pin")!=native._sha256(key):
        raise PermissionError("independent_authority_key_mismatch")
    return native._load_public_key(key)


def _revoke_generation_authority(conn, native, *, preserve_grant_id=None):
    """Fence inherited authority while retaining one live cutover claim."""
    now = native._utc()
    conn.execute("UPDATE lite_lifecycle_workspace SET authority_epoch=authority_epoch+1")
    conn.execute("UPDATE lite_lifecycle_grants SET revoked_at=? WHERE revoked_at IS NULL", (now,))
    if preserve_grant_id is None:
        conn.execute("UPDATE lite_lifecycle_release_execution SET state='revoked',revoked_at=? WHERE state IN ('pending','claimed','prepared','cutover_claimed')", (now,))
    else:
        conn.execute("UPDATE lite_lifecycle_release_execution SET state='revoked',revoked_at=? WHERE state IN ('pending','claimed','prepared','cutover_claimed') AND grant_id != ?", (now, preserve_grant_id))
        # The target clone advances the authority epoch by design. Mark the
        # one already-claimed cutover so its terminal owner can distinguish
        # this internal generation fence from an external stale-authority
        # change. The binding itself remains immutable and is revalidated by
        # finish_cutover with the explicit generation-fence option.
        conn.execute("UPDATE lite_lifecycle_release_execution SET reason_code='generation_authority_fenced' WHERE grant_id=? AND state='cutover_claimed' AND revoked_at IS NULL", (preserve_grant_id,))
    conn.execute("UPDATE lite_lifecycle_policy_execution SET revoked_at=? WHERE revoked_at IS NULL", (now,))


def _migrate_copy(path,source,contract,scope,native,*,preserve_grant_id=None):
    from api_fastapi.db.migrations import discover_migrations,_statements
    from api_fastapi.services.lite_release_migration_rehearsal import _authorizer,MAX_STATEMENTS
    from api_fastapi.services import lite_release_package as package
    deadline = time.monotonic_ns()+120*10**9
    with contextlib.closing(sqlite3.connect(path,isolation_level=None)) as conn:
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.set_progress_handler(lambda:int(time.monotonic_ns()>=deadline),1000)
        conn.execute("BEGIN IMMEDIATE")
        for m in discover_migrations(source/package.MIGRATION_PREFIX)[scope["current_schema"]:]:
            conn.set_authorizer(_authorizer)
            try:
                for i,statement in enumerate(_statements(m.sql)):
                    if i>=MAX_STATEMENTS or time.monotonic_ns()>=deadline:
                        raise PermissionError("coordinated_migration_budget")
                    conn.execute(statement)
            finally:
                conn.set_authorizer(None)
            conn.execute("INSERT INTO schema_migrations(version,name,applied_at,checksum) VALUES(?,?,?,?)",
                (m.version,m.name,native._utc(),m.checksum))
        # The offline clone must not carry executable authority into a new
        # generation. A live coordinated cutover is the one exception: its
        # already-claimed row is part of the durable terminal evidence and
        # must survive the database switch until finish_cutover commits it.
        _revoke_generation_authority(conn, native, preserve_grant_id=preserve_grant_id)
        conn.execute("COMMIT")
    return native.validate_database(path,contract,expected_schema=scope["target_schema"])


def _capture_quiesced_checkpoint(*, controller, database_path, native, checkpoint,
                                 expected_sha256=None):
    """Capture one owned SQLite snapshot after the writer fence is held.

    The release-execution claim is itself an audited SQLite mutation.  The
    live owner therefore captures and verifies the pre-claim snapshot first,
    then captures the claim-inclusive snapshot used as the generation and
    recovery input.  Keeping this operation explicit prevents a claim write
    from being misreported as unexplained database drift.
    """
    controller._quiesced_database()
    checkpoint = Path(checkpoint)
    native._copy_sqlite_backup(database_path(), checkpoint)
    actual = native._sha256(checkpoint)
    if expected_sha256 is not None and actual != expected_sha256:
        raise PermissionError("live_checkpoint_changed")
    return actual


class LiveQualificationServiceAdapter:
    """Existing runtime owners bound to one disposable qualification root."""

    isolated_qualification = True
    _HEALTH_OBSERVATIONS = 3
    _HEALTH_POLL_SECONDS = 1
    _HEALTH_MAX_WAIT_SECONDS = 120

    def __init__(self, native, binding, scope, assets, runtime_root,
                 *, previous_pwa_target=None, previous_opa_target=None,
                 policy_source_dir=None, artifact_sha256=None):
        self.native = native
        self.binding = binding
        self.scope = scope
        self.assets = Path(assets)
        self.runtime_root = Path(runtime_root)
        self.candidate_runtime_root = Path(runtime_root)
        self.policy_source_dir = Path(policy_source_dir) if policy_source_dir is not None else self.runtime_root / "security/policies/opa/pocketlab"
        self.artifact_sha256 = str(artifact_sha256 or scope.get("source_sha256") or "")
        self.events = []
        self.last_owner_failure = None
        self._recovery_identity = None
        pwa = binding["root"] / "pwa_dist"
        active_pwa = pwa / "current"
        active_opa = binding["state"] / "opa" / "active"
        self.previous_pwa_target = previous_pwa_target if previous_pwa_target is not None else self._relative_target(active_pwa, pwa)
        self.previous_opa_target = previous_opa_target if previous_opa_target is not None else self._relative_target(active_opa, binding["state"] / "opa")
        self.env = os.environ.copy()
        self.env.update({
            "POCKETLAB_PROFILE": "lite",
            "POCKETLAB_LITE": "1",
            "POCKETLAB_ENVIRONMENT": "qualification",
            "POCKETLAB_HARNESS_ENABLED": "1",
            "POCKETLAB_HARNESS_DESTRUCTIVE": "0",
            "POCKETLAB_QUALIFICATION_OWNER": "0",
            "POCKETLAB_TEST_AUTH_BYPASS": "0",
            "POCKETLAB_RELEASE_COORDINATED_EXECUTION": "1",
            "POCKETLAB_REPO_ROOT": str(self.runtime_root),
            # The live owner must execute the code from the authenticated
            # staged package.  The review checkout remains available only for
            # the bounded source/policy assets needed by the candidate.
            "PYTHONPATH": os.pathsep.join((
                str(self.runtime_root / "runtime"),
                str(self.runtime_root / "runtime" / "supervisors"),
                os.environ.get("PYTHONPATH", ""),
            )),
            # Bootstrap reconciliation derives its state authority from this
            # qualification variable.  The review process has a different
            # value, so leaving the inherited value in place can make the
            # live owner start against the baseline state tree after the
            # candidate database has been promoted.
            "POCKETLAB_BASE_DIR": str(binding["root"]),
            "POCKETLAB_QUALIFICATION_STATE_DIR": str(binding["state"]),
            "STATE_DIR": str(binding["state"]),
            "POCKET_LAB_BASE_DIR": str(binding["root"]),
            "POCKET_LAB_PWA_DIR": str(pwa),
            "PWA_DIR": str(pwa),
            "POCKETLAB_LITE_PWA_CURRENT_LINK": str(pwa / "current"),
            "POCKETLAB_LITE_PWA_RELEASES_DIR": str(pwa / "releases"),
            "POCKETLAB_STATE_DIR": str(binding["state"]),
            "POCKETLAB_LITE_DB_PATH": str(binding["database"]),
            "POCKETLAB_OPA_ACTIVE_POLICY_DIR": str(binding["state"] / "opa" / "active"),
            "POCKETLAB_OPA_POLICY_SOURCE_DIR": str(self.policy_source_dir),
            "POCKETLAB_CADDYFILE": str(binding["caddyfile"]),
            "POCKETLAB_OPA_URL": binding["opa_url"],
            "POCKETLAB_LOCAL_DIST_ZIP": str(self.assets / "dist.zip"),
            "POCKETLAB_LOCAL_RELEASE_MANIFEST": str(self.assets / "pocketlab-lite-release.json"),
            "POCKETLAB_LOCAL_RELEASE_CHECKSUMS": str(self.assets / "checksums.txt"),
            "POCKETLAB_LOCAL_RELEASE_TAG": str(scope["release_tag"]),
            "PM2_HOME": str(binding["pm2_home"]),
        })
        self.env["PWA_DIR"] = str(pwa)

    @staticmethod
    def _relative_target(link, parent):
        try:
            if not Path(link).is_symlink():
                return None
            target = Path(link).resolve(strict=True)
            return target.relative_to(Path(parent).resolve(strict=True)).as_posix()
        except (OSError, ValueError):
            return None

    def _restore_pointer(self, link, parent, relative, label):
        if not isinstance(relative, str) or not relative or relative.startswith("/") or ".." in Path(relative).parts:
            raise self.native.PromotionError("recovery_previous_pointer_invalid", f"The prior {label} pointer is unavailable.")
        parent = Path(parent).resolve(strict=True)
        target = (parent / relative).resolve(strict=True)
        try:
            target.relative_to(parent)
        except ValueError as exc:
            raise self.native.PromotionError("recovery_previous_pointer_invalid", f"The prior {label} pointer escaped the qualification root.") from exc
        if not target.is_dir() or target.is_symlink():
            raise self.native.PromotionError("recovery_previous_pointer_invalid", f"The prior {label} target is unavailable.")
        link = Path(link)
        link.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = link.parent / f".{link.name}.recovery.next"
        temporary.unlink(missing_ok=True)
        temporary.symlink_to(os.path.relpath(target, link.parent))
        os.replace(temporary, link)

    def _run(self, command, *, timeout=120, capture=False, env=None, cwd=None):
        command_name = Path(str(command[1] if len(command) > 1 and str(command[0]) in {"bash", "sh", "python", "python3"} else command[0])).name
        try:
            result = subprocess.run(command, cwd=str(cwd or self.runtime_root), env=dict(env or self.env),
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
                stderr=subprocess.PIPE if capture else subprocess.DEVNULL,
                text=True, timeout=timeout, check=False)
        except (OSError, subprocess.SubprocessError) as exc:
            self.last_owner_failure = {"command": command_name, "reason_code": "runtime_owner_unavailable", "error_type": type(exc).__name__, "sanitized": True}
            raise self.native.PromotionError("runtime_owner_unavailable", "The isolated runtime owner could not be invoked.", self.last_owner_failure) from exc
        if result.returncode != 0:
            self.last_owner_failure = {
                "command": command_name,
                "reason_code": "runtime_owner_failed",
                "returncode": int(result.returncode),
                "stdout_tail": _sanitize_owner_output(result.stdout, self.runtime_root),
                "stderr_tail": _sanitize_owner_output(result.stderr, self.runtime_root),
                "sanitized": True,
            }
            raise self.native.PromotionError("runtime_owner_failed", "The isolated runtime owner rejected the candidate.", self.last_owner_failure)
        return result

    def _pm2_json(self):
        result = self._run(["pm2", "jlist"], timeout=15, capture=True)
        try:
            payload = json.loads(result.stdout)
        except (TypeError, ValueError) as exc:
            raise self.native.PromotionError("runtime_identity_unavailable", "The isolated PM2 owner returned invalid identity data.") from exc
        return payload if isinstance(payload, list) else []

    def _snapshot(self):
        services = {}
        for item in self._pm2_json():
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                continue
            env = item.get("pm2_env") if isinstance(item.get("pm2_env"), dict) else {}
            services[item["name"]] = {
                "status": str(env.get("status") or "unknown").lower(),
                "pid_present": bool(env.get("pid")),
                "version_present": bool(str(env.get("version") or "")),
            }
        return {"available": True, "services": services, "sanitized": True}

    def snapshot(self):
        return self._snapshot()

    def quiesce(self):
        self.events.append("quiesce")
        for name in ("pocket-api", "pocket-worker", "pocket-node-agent",
                     "pocketlab-core-supervisor", "pocketlab-runtime-reconciler"):
            self._run(["pm2", "stop", name], timeout=30)
        snapshot = self._snapshot()
        if any(snapshot["services"].get(name, {}).get("status") == "online"
               for name in ("pocket-api", "pocket-worker", "pocket-node-agent",
                            "pocketlab-core-supervisor", "pocketlab-runtime-reconciler")):
            raise self.native.PromotionError("writer_quiescence_failed", "An isolated writer remained online.")
        return {"status": "quiesced", "services": snapshot, "sanitized": True}

    def _activate_opa(self):
        script = self.runtime_root / "bootstrap/scripts/lite/prepare-opa-policy.sh"
        expected = str(self.scope["policy_baseline"])
        stage_root = self.binding["state"] / "opa" / "stage"
        if not _staged_policy_is_valid(stage_root, expected):
            raise self.native.PromotionError("policy_identity_mismatch", "The staged OPA policy did not match the admitted revision.")
        # The policy lifecycle owner has already staged and admitted this
        # exact revision.  Activating through the existing supervisor-owned
        # pointer preserves its canonical manifest identity; invoking the
        # shell helper's source-tree ``stage`` action here would derive a
        # different digest and could never prove the database-bound revision.
        self._run(["bash", str(script), "activate", expected], timeout=30)

    def activate(self, release_root):
        self.events.append("activate")
        selected_root = Path(release_root).resolve(strict=True)
        candidate_root = getattr(self, "candidate_runtime_root", self.runtime_root)
        candidate_activation = selected_root == Path(candidate_root).resolve(strict=True)
        selected_env = dict(self.env)
        selected_env["PYTHONPATH"] = os.pathsep.join(filter(None, (
            str(selected_root / "runtime"),
            str(selected_root / "runtime" / "supervisors"),
            self.env.get("PYTHONPATH", ""),
        )))
        selected_env["POCKETLAB_COORDINATED_RUNTIME_ROOT"] = str(selected_root)
        if not candidate_activation and isinstance(self._recovery_identity, dict):
            selected_env["POCKETLAB_LITE_SOURCE_COMMIT"] = str(
                self._recovery_identity.get("backend_source_commit") or ""
            )
        reconcile = selected_root / "bootstrap/scripts/lite/reconcile-runtime.sh"
        if candidate_activation:
            self.runtime_root = selected_root
            self.env = selected_env
            install = self.runtime_root / "bootstrap/scripts/install-pwa-ui.sh"
            self._run(["bash", str(install)], timeout=180, env=self.env, cwd=self.runtime_root)
            self._activate_opa()
        else:
            self._restore_pointer(self.binding["root"] / "pwa_dist/current",
                self.binding["root"] / "pwa_dist", self.previous_pwa_target, "PWA")
            self._restore_pointer(self.binding["state"] / "opa/active",
                self.binding["state"] / "opa", self.previous_opa_target, "OPA")
            self.runtime_root = selected_root
            self.env = selected_env
            self.policy_source_dir = selected_root / "security/policies/opa/pocketlab"
        if not reconcile.is_file() or reconcile.is_symlink():
            raise self.native.PromotionError("runtime_controller_missing", "The selected runtime reconciliation controller is unavailable.")
        self._run(["bash", str(reconcile), "--repair", "--reason", "coordinated_live_qualification"], timeout=180, env=self.env, cwd=self.runtime_root)
        return {"status": "activated", "service_owner": "runtime-reconciler",
                "release_root": str(release_root), "sanitized": True}

    def _probe(self, base, path):
        try:
            with urlopen(str(base).rstrip("/") + path, timeout=4) as response:
                body = response.read(128 * 1024)
                try:
                    payload = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, ValueError):
                    # The same-origin proxy's root is the PWA document, not
                    # a JSON health endpoint.  Preserve the HTTP observation
                    # while keeping structured payload checks fail-closed for
                    # endpoints that require JSON (OPA and runtime probes).
                    payload = {}
                return int(response.status), payload if isinstance(payload, dict) else {}
        except (OSError, ValueError, TypeError):
            return 0, {}

    def _runtime_identity(self):
        """Read the prepared owner projection from the active runtime DB.

        ``/api/lite/runtime`` is a PM2/worker contract and intentionally does
        not claim the full installed identity.  The reconciler publishes the
        complete identity into the prepared projection, which is the
        authoritative bounded observation for this execution owner.
        """
        try:
            from api_fastapi.db.connection import connection
            from api_fastapi.services import lite_runtime_identity
            with connection() as conn:
                return lite_runtime_identity.public_projection(conn)
        except Exception:
            return {}

    def _pwa_identity(self):
        marker = self.binding["root"] / "pwa_dist/installed-release-identity.json"
        if marker.is_symlink() or not marker.is_file():
            raise self.native.PromotionError("pwa_identity_unavailable", "The installed PWA identity marker is unavailable.")
        try:
            payload = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise self.native.PromotionError("pwa_identity_unavailable", "The installed PWA identity marker is unavailable.")
        if not isinstance(payload, dict) or payload.get("verified") is not True:
            raise self.native.PromotionError("pwa_identity_invalid", "The installed PWA identity marker is invalid.")
        return payload

    def _pwa_matches(self, expected):
        try:
            payload = self._pwa_identity()
        except Exception:
            return False
        return (payload.get("source_commit") == expected.get("frontend_source_commit")
                and payload.get("artifact_sha256") == expected.get("frontend_artifact_sha256")
                and payload.get("release_tag") == expected.get("frontend_generation")
                and payload.get("verified") is True)

    def _opa_matches(self, expected):
        status, payload = self._probe(self.binding["opa_url"], "/v1/data/pocketlab/meta/revision")
        return status == 200 and payload.get("result") == expected.get("policy_revision")

    def _database_schema(self, database=None):
        selected_database = Path(database or self.binding["database"]).expanduser().resolve(strict=True)
        try:
            with sqlite3.connect(str(selected_database), timeout=2) as conn:
                row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
                value = int(row[0] or 0) if row else 0
        except (OSError, sqlite3.Error, TypeError, ValueError) as exc:
            raise self.native.PromotionError("runtime_identity_unavailable", "The isolated SQLite migration ledger could not be observed.") from exc
        if value <= 0:
            raise self.native.PromotionError("runtime_identity_unavailable", "The isolated SQLite migration ledger is incomplete.")
        return value

    def _observed_opa_revision(self):
        status, payload = self._probe(self.binding["opa_url"], "/v1/data/pocketlab/meta/revision")
        revision = payload.get("result") if isinstance(payload, dict) else None
        if status != 200 or not isinstance(revision, str) or not revision:
            raise self.native.PromotionError("policy_identity_unavailable", "The active isolated OPA revision could not be observed.")
        return revision

    def capture_previous_identity(self, previous_pointer):
        pwa = self._pwa_identity()
        policy = self._observed_opa_revision()
        baseline_database = self.env.get("POCKETLAB_QUALIFICATION_BASELINE_DATABASE")
        return {
            "backend_source_commit": str(previous_pointer.get("source_commit") or ""),
            "backend_artifact_sha256": str(previous_pointer.get("artifact_sha256") or ""),
            "backend_source_inventory_sha256": str(previous_pointer.get("payload_sha256") or ""),
            "frontend_source_commit": str(pwa.get("source_commit") or ""),
            "frontend_artifact_sha256": str(pwa.get("artifact_sha256") or ""),
            "frontend_generation": str(pwa.get("release_tag") or ""),
            "policy_revision": policy,
            "sqlite_schema_version": self._database_schema(baseline_database),
            "coordinated_generation": str(previous_pointer.get("generation") or ""),
            "sanitized": True,
        }

    def set_recovery_identity(self, identity):
        if not isinstance(identity, dict):
            raise self.native.PromotionError("recovery_identity_unavailable", "The recovery journal has no prior runtime identity.")
        required = (
            "backend_source_commit", "backend_artifact_sha256",
            "frontend_source_commit", "frontend_artifact_sha256",
            "frontend_generation", "policy_revision",
            "sqlite_schema_version", "coordinated_generation",
        )
        if any(not str(identity.get(key) or "") for key in required):
            raise self.native.PromotionError("recovery_identity_unavailable", "The recovery journal has an incomplete prior runtime identity.")
        self._recovery_identity = dict(identity)

    def restore_previous_identity(self, journal):
        relative = journal.get("previous_pwa_identity_file")
        expected_digest = journal.get("previous_pwa_identity_sha256")
        if not isinstance(relative, str) or Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise self.native.PromotionError("recovery_pwa_identity_invalid", "The prior PWA identity path is invalid.")
        source_path = Path(self.binding["state"]) / "backend-runtime" / "promotions" / relative
        parent = (Path(self.binding["state"]) / "backend-runtime" / "promotions").resolve(strict=True)
        if source_path.is_symlink() or not source_path.is_file():
            raise self.native.PromotionError("recovery_pwa_identity_invalid", "The prior PWA identity is unavailable.")
        source = source_path.resolve(strict=True)
        try:
            source.relative_to(parent)
        except ValueError as exc:
            raise self.native.PromotionError("recovery_pwa_identity_invalid", "The prior PWA identity escaped the promotion root.") from exc
        if self.native._sha256(source) != expected_digest:
            raise self.native.PromotionError("recovery_pwa_identity_invalid", "The prior PWA identity changed.")
        try:
            prior_identity = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise self.native.PromotionError("recovery_pwa_identity_invalid", "The prior PWA identity is not valid JSON.") from exc
        expected_identity = journal.get("previous_runtime_identity")
        if not isinstance(expected_identity, dict) or any(
            prior_identity.get(marker) != expected_identity.get(identity_key)
            for marker, identity_key in (
                ("source_commit", "frontend_source_commit"),
                ("artifact_sha256", "frontend_artifact_sha256"),
                ("release_tag", "frontend_generation"),
            )
        ) or prior_identity.get("verified") is not True:
            raise self.native.PromotionError("recovery_pwa_identity_invalid", "The prior PWA identity does not match the recovery journal.")
        target = Path(self.binding["root"]) / "pwa_dist" / "installed-release-identity.json"
        temporary = target.with_name(f".{target.name}.recovery.next")
        temporary.write_bytes(source.read_bytes())
        os.chmod(temporary, 0o600)
        os.replace(temporary, target)
        self.native._fsync_directory(target.parent)

    def health(self, *, expected=None):
        self.events.append("health")
        if expected is None:
            expected = {
                "backend_source_commit": self.scope.get("source_commit"),
                "backend_artifact_sha256": self.artifact_sha256,
                "frontend_source_commit": self.scope.get("source_commit"),
                "frontend_artifact_sha256": self.scope.get("frontend_sha256"),
                "frontend_generation": self.scope.get("release_tag"),
                "policy_revision": self.scope.get("policy_baseline"),
                "sqlite_schema_version": self.scope.get("target_schema"),
                "coordinated_generation": _coordinated_generation(self.scope),
            }
        observations = 0
        runtime_identity = False
        identity = {}
        baseline_identity = (
            isinstance(expected, dict)
            and str(expected.get("backend_source_commit") or "") != str(self.scope.get("source_commit") or "")
            and int(expected.get("sqlite_schema_version") or 0) < int(self.scope.get("target_schema") or 0)
        )
        deadline = time.monotonic() + self._HEALTH_MAX_WAIT_SECONDS
        while observations < self._HEALTH_OBSERVATIONS and time.monotonic() < deadline:
            snapshot = self._snapshot()
            required = ("pocket-api", "pocket-worker", "pocket-node-agent",
                        "pocketlab-core-supervisor", "pocketlab-runtime-reconciler",
                        "pocket-nats", "pocket-opa", "caddy-proxy")
            processes = all(snapshot["services"].get(name, {}).get("status") == "online" for name in required)
            health_status, _ = self._probe(self.binding["api_url"], "/health")
            ready_status, _ = self._probe(self.binding["api_url"], "/ready")
            runtime_status, _ = self._probe(self.binding["api_url"], "/api/lite/runtime")
            proxy_status, _ = self._probe(self.binding["proxy_url"], "/")
            if baseline_identity:
                # The exact main baseline predates the candidate's runtime
                # identity projection.  Recovery must still prove the
                # restored source pointer, PWA/OPA identities and SQLite
                # ledger independently; it must not pretend that a missing
                # legacy projection is a stable candidate identity.
                pointer = self.native._read_pointer(self.binding["state"])
                schema_ok = self._database_schema() == int(expected.get("sqlite_schema_version") or 0)
                pointer_ok = (
                    pointer.get("source_commit") == expected.get("backend_source_commit")
                    and (not expected.get("backend_artifact_sha256")
                         or pointer.get("artifact_sha256") == expected.get("backend_artifact_sha256"))
                    and (not expected.get("coordinated_generation")
                         or pointer.get("generation") == expected.get("coordinated_generation"))
                )
                runtime_status_ok = runtime_status in {200, 404}
                identity = {
                    "status": "legacy_baseline_observed",
                    "source_commit": pointer.get("source_commit"),
                    "sqlite_schema_version": self._database_schema(),
                    "runtime_identity_projection": "not_available_on_baseline",
                    "sanitized": True,
                }
                runtime_identity = runtime_status_ok and schema_ok and pointer_ok
            else:
                identity = self._runtime_identity()
                runtime_identity = (runtime_status == 200
                    and identity.get("status") == "stable"
                    and identity.get("execution_eligible") is True
                    and identity.get("converged") is True
                    and identity.get("authenticated_source_commit") == expected.get("backend_source_commit")
                    and identity.get("installed_artifact_sha256") == expected.get("backend_artifact_sha256")
                    and identity.get("frontend_generation") == expected.get("frontend_generation")
                    and identity.get("loaded_policy_revision") == expected.get("policy_revision")
                    and identity.get("sqlite_schema_version") == expected.get("sqlite_schema_version")
                    and identity.get("coordinated_generation") == expected.get("coordinated_generation"))
            sample_ok = (processes and health_status == 200 and ready_status == 200
                and proxy_status == 200 and self._pwa_matches(expected) and self._opa_matches(expected)
                and runtime_identity)
            # Runtime reconciliation has its own bounded stable-uptime and
            # consecutive-observation contract.  A newly activated isolated
            # generation can therefore be healthy at the process/API level
            # while its independent identity projection is still
            # transitioning.  Keep sampling within this explicit
            # qualification-only bound instead of treating the first
            # transitioning observation as a terminal failure.
            observations = observations + 1 if sample_ok else 0
            if observations < self._HEALTH_OBSERVATIONS:
                time.sleep(self._HEALTH_POLL_SECONDS)
        return {"healthy": observations >= self._HEALTH_OBSERVATIONS,
                "consecutive_observations": observations,
                "runtime_identity_stable": runtime_identity,
                "runtime_identity": identity if isinstance(identity, dict) else {},
                "sanitized": True}

    def resume(self):
        self.events.append("resume")
        return {"status": "resumed", "sanitized": True}

    def writes_observed(self, database, checkpoint_sha256):
        return self.native._sha256(database) != checkpoint_sha256

    def finalize_recovery_claim(self, journal):
        """Finalize the failed live claim before restoring the baseline DB.

        The live candidate database contains the audited cutover claim, while
        the recovery checkpoint is the older baseline image.  The native
        recovery owner calls this hook after its newer-write fence and before
        replacing the database, so the owner mutation cannot be confused with
        an untrusted post-cutover write.
        """
        _native, execution, _trust, _preflight, _package, _q, _database_path, _read_connection = _runtime()
        grant_id = str(journal.get("grant_id") or "")
        authorization_sha256 = str(journal.get("authorization_digest") or "")
        if not grant_id or not authorization_sha256:
            raise self.native.PromotionError("recovery_grant_binding_invalid", "The interrupted live claim is not bound to its promotion authority.")
        finalization = execution.finish_cutover(
            grant_id,
            authorization_sha256,
            rehearsed=False,
        )
        if finalization != "failed":
            raise self.native.PromotionError("recovery_grant_finalization_invalid", "The interrupted live claim could not be finalized as failed.")
        return {
            "status": "failed_grant_finalized",
            "grant_id_present": True,
            "finalization": finalization,
            "sanitized": True,
        }


def _live_activate(grant_id, *, authorization, promotion_public_key, recovery_authorization,
                   recovery_public_key, confirm_cutover, binding):
    native,execution,trust,preflight,package,q,database_path,read_connection = _runtime()
    if not confirm_cutover:
        raise PermissionError("explicit_isolated_cutover_required")
    root = _workspace(execution, q, grant_id)
    from cryptography.hazmat.primitives import serialization
    pk = _pin(native, promotion_public_key, "POCKETLAB_RELEASE_PROMOTION_KEY_SHA256")
    rk = _pin(native, recovery_public_key, "POCKETLAB_RELEASE_RECOVERY_KEY_SHA256")
    if pk.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw) == rk.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw):
        raise PermissionError("independent_recovery_key_required")
    with native._FileLock(execution.state_root() / "backend-runtime" / "promotion.lock"):
        with read_connection() as conn:
            row, scope = execution.current(conn, grant_id, states=("prepared",))
        from api_fastapi.services.qualification_host_policy import promotion_pins
        promotion_pins(json.loads(row["binding_json"]), native._sha256(promotion_public_key),
                       native._sha256(recovery_public_key))
        doc = native._read_json(root / "preflight.json", label="coordinated checkpoint")
        directory, handoff = execution.read_handoff(grant_id, row["handoff_sha256"])
        if (doc["scope"] != scope or handoff["scope"] != scope
                or doc["handoff_sha256"] != row["handoff_sha256"]
                or doc["source_tree_sha256"] != _tree_digest(root / "source", native)
                or doc["frontend_tree_sha256"] != _tree_digest(root / "frontend", native)):
            raise PermissionError("coordinated_checkpoint_changed")
        checkpoint_backend_artifact = doc.get("backend_artifact")
        if not isinstance(checkpoint_backend_artifact, dict):
            raise PermissionError("coordinated_backend_artifact_unbound")
        device = "qualification-" + os.environ["POCKETLAB_QUALIFICATION_RUN_ID"]
        expected = {"candidate_sha": scope["source_commit"], "current_production_sha": scope["baseline_commit"],
            "target_device_id": device, "target_schema": scope["target_schema"],
            "artifact_sha256": scope["source_sha256"], "backup_receipt_sha256": doc["checkpoint_sha256"],
            "restore_receipt_sha256": doc["checkpoint_sha256"],
            "preflight_sha256": native._sha256(root / "preflight.json")}
        auth = native.verify_authorization(authorization, expected=expected, public_key=promotion_public_key)
        runtime_root = binding["runtime_root"]
        installed_runtime_root, backend_artifact = _stage_authenticated_backend(root, binding, scope, native, device)
        if backend_artifact.get("artifact_sha256") != checkpoint_backend_artifact.get("artifact_sha256"):
            raise PermissionError("coordinated_backend_artifact_changed")
        policy_source_dir = root / "source" / "security" / "policies" / "opa" / "pocketlab"
        if policy_source_dir.is_symlink() or not policy_source_dir.is_dir():
            raise PermissionError("candidate_policy_source_unavailable")
        try:
            policy_source_dir.resolve(strict=True).relative_to(root.resolve(strict=True))
        except ValueError as exc:
            raise PermissionError("candidate_policy_source_outside_workspace") from exc
        inputs = native.PromotionInputs(execution.state_root(), database_path(), installed_runtime_root,
            scope["source_commit"], scope["baseline_commit"], device, backend_artifact["artifact_sha256"], {}, {}, {},
            expected["preflight_sha256"], root / "candidate-assets" / package.SOURCE_ASSET)
        adapter = LiveQualificationServiceAdapter(
            native, binding, scope, root / "candidate-assets", installed_runtime_root,
            policy_source_dir=policy_source_dir,
            artifact_sha256=backend_artifact["artifact_sha256"],
        )
        controller = native.PromotionController(inputs, adapter)
        # The QL-I recovery owner resolves the journal from the one-shot grant
        # identity.  Do not retain the native controller's random journal
        # directory here: a random path cannot be independently read back or
        # reconciled after the cutover process disappears.  The grant is
        # already validated by the release-execution row above, and one grant
        # owns exactly one promotion journal for this isolated run.
        controller.journal_path = (
            execution.state_root() / "backend-runtime" / "promotions" /
            grant_id / "journal.json"
        )
        if controller.journal_path.exists() or controller.journal_path.is_symlink():
            raise PermissionError("coordinated_promotion_journal_already_exists")
        recovery_expected = {"candidate_sha": scope["source_commit"], "current_production_sha": scope["baseline_commit"],
            "target_device_id": device, "checkpoint_sha256": doc["checkpoint_sha256"]}
        recovery_digest = controller._verify_recovery(recovery_authorization, recovery_public_key, recovery_expected)
        if native.reconcile_promotions(execution.state_root())["status"] != "stable":
            raise PermissionError("unresolved_promotion_journal")
        previous_pointer = native._read_pointer(binding["state"])
        if previous_pointer.get("kind") not in {"artifact", "source_checkout"}:
            raise PermissionError("previous_pointer_invalid")
        # Capture the independently observed pre-cutover identity before any
        # writer or pointer mutation. Recovery must validate this exact prior
        # state; the candidate scope is not a valid recovery expectation.
        previous_identity = adapter.capture_previous_identity(previous_pointer)
        os.environ["POCKETLAB_PROCESS_ROLE"] = "coordinated-promotion-controller"
        controller.journal_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        previous_marker = binding["root"] / "pwa_dist" / "installed-release-identity.json"
        previous_pwa_identity_path = controller.journal_path.parent / "previous-pwa-identity.json"
        shutil.copyfile(previous_marker, previous_pwa_identity_path)
        os.chmod(previous_pwa_identity_path, 0o600)
        previous_pwa_identity_sha256 = native._sha256(previous_pwa_identity_path)
        # Recovery resolves retained identity evidence relative to the owned
        # promotions directory.  Persist the complete promotion-relative
        # path, not only the basename, because each journal has its own
        # evidence directory and a basename would resolve to the wrong
        # location (or to an unrelated file from another promotion).
        promotions_root = controller.journal_path.parent.parent
        previous_pwa_identity_relative = previous_pwa_identity_path.relative_to(promotions_root).as_posix()
        controller._journal({"phase": "admitted", "status": "running", "mode": "live_isolated_qualification",
            "grant_id": grant_id, "handoff_sha256": row["handoff_sha256"],
            "authorization_digest": auth["authorization_digest"], "recovery_authorization_digest": recovery_digest,
            "candidate_sha": scope["source_commit"], "current_production_sha": scope["baseline_commit"],
            "previous_pointer": previous_pointer,
            "candidate_release_root": str(installed_runtime_root),
            "backend_artifact_sha256": backend_artifact["artifact_sha256"],
            "previous_pwa_target": adapter.previous_pwa_target,
            "previous_opa_target": adapter.previous_opa_target,
            "previous_runtime_identity": previous_identity,
            "previous_pwa_identity_file": previous_pwa_identity_relative,
            "previous_pwa_identity_sha256": previous_pwa_identity_sha256})
        claimed = False
        finalized = False
        cutover_observed = False
        try:
            controller._consume_once("promotion", auth["authorization_digest"])
            from api_fastapi.db.migrations import discover_migrations
            contract = [{"version": m.version, "name": m.name, "checksum": m.checksum}
                        for m in discover_migrations(root / "source" / package.MIGRATION_PREFIX)]
            if native._sha256_bytes(native._canonical(contract)) != doc["contract_sha256"]:
                raise PermissionError("coordinated_migration_contract_changed")
            quiesce = adapter.quiesce()
            if quiesce.get("status") != "quiesced":
                raise PermissionError("writer_quiescence_failed")
            control_checkpoint = controller.journal_path.parent / "control-checkpoint-pre-claim.sqlite3"
            pre_claim_sha = _capture_quiesced_checkpoint(
                controller=controller, database_path=database_path, native=native,
                checkpoint=control_checkpoint,
                expected_sha256=doc.get("control_checkpoint_sha256") or doc["checkpoint_sha256"])
            # The claim is an actual backend-owner mutation and is deliberately
            # made only after the prepared checkpoint has been independently
            # matched.  Capture its audited state as the immutable input for
            # the target generation so finish_cutover survives the DB switch.
            execution.claim_cutover(grant_id, row["handoff_sha256"], auth["authorization_digest"])
            claimed = True
            control_checkpoint = controller.journal_path.parent / "control-checkpoint.sqlite3"
            control_checkpoint_sha = _capture_quiesced_checkpoint(
                controller=controller, database_path=database_path, native=native,
                checkpoint=control_checkpoint)
            if control_checkpoint_sha == pre_claim_sha:
                raise PermissionError("cutover_claim_not_observed")
            controller._journal({"phase": "checkpointed", "status": "running",
                "checkpoint_sha256": doc["checkpoint_sha256"],
                "control_checkpoint_sha256": control_checkpoint_sha,
                "recovery_authorization_checkpoint_sha256": doc["checkpoint_sha256"],
                "pre_claim_checkpoint_sha256": pre_claim_sha,
                "claim_observed": True})
            _qualification_interrupt_after(native, "checkpointed")
            target = root / "generation"
            target.mkdir(mode=0o700, exist_ok=False)
            database = target / "database.sqlite3"
            native._copy_sqlite_backup(control_checkpoint, database)
            migration = _migrate_copy(database, root / "source", contract, scope, native,
                                       preserve_grant_id=grant_id)
            controller._journal({"phase": "database_staged", "status": "running",
                "database_sha256": migration["sha256"],
                "checkpoint_sha256": doc["checkpoint_sha256"],
                "control_checkpoint_sha256": control_checkpoint_sha})
            _qualification_interrupt_after(native, "database_staged")
            with read_connection() as conn:
                current, _ = execution.current(conn, grant_id, states=("cutover_claimed",))
                if current["cutover_authorization_sha256"] != auth["authorization_digest"]:
                    raise PermissionError("cutover_authority_changed")
            coordinated_generation = _coordinated_generation(scope)
            controller._journal({"phase": "cutover_started", "status": "running",
                "coordinated_generation": coordinated_generation})
            _qualification_interrupt_after(native, "cutover_started")
            generation = {"schema_version": 1, "source_commit": scope["source_commit"],
                "frontend_sha256": scope["frontend_sha256"], "policy_revision": scope["policy_baseline"],
                "schema": scope["target_schema"], "database_sha256": migration["sha256"],
                "handoff_sha256": row["handoff_sha256"], "production_execution": False,
                "coordinated_generation": coordinated_generation,
                "runtime_convergence": "pending"}
            native._atomic_json(binding["state"] / "backend-runtime" / "active.json", {
                "kind": "artifact", "source_commit": scope["source_commit"],
                "release_root": str(installed_runtime_root), "artifact_sha256": backend_artifact["artifact_sha256"],
                "generation": generation["coordinated_generation"]})
            os.replace(database, database_path())
            native._fsync_directory(Path(database_path()).parent)
            controller._journal({"phase": "pointer_and_database_promoted", "status": "running",
                "database_sha256": native._sha256(database_path())})
            cutover_observed = True
            _qualification_interrupt_after(native, "pointer_and_database_promoted")
            # The adapter is bound to the exact authenticated runtime tree
            # staged above.  Passing the pre-cutover qualification runtime
            # here selects the adapter's rollback branch, restoring the old
            # PWA/OPA pointers and making convergence fail closed even though
            # the backend artifact and database have already switched.
            activated = adapter.activate(installed_runtime_root)
            health = adapter.health()
            if health.get("healthy") is not True or int(health.get("consecutive_observations") or 0) < 3:
                raise native.PromotionError("post_activation_health_failed", "The live isolated runtime did not converge.")
            adapter.resume()
            disposition = execution.finish_cutover(grant_id, auth["authorization_digest"], rehearsed=False, verified=True)
            if disposition != "committed":
                raise PermissionError("cutover_authority_changed_at_completion")
            finalized = True
            generation["runtime_convergence"] = "confirmed"
            controller._journal({"phase": "committed", "status": "committed", "runtime_convergence": "confirmed",
                "production_execution": False, "qualification_execution": True,
                "activation": activated, "health": health})
            return {"status": "committed", "generation": generation, "production_execution": False,
                    "qualification_execution": True, "health": health}
        except Exception as exc:
            failure_code = getattr(exc, "reason_code", "coordinated_live_cutover_failed")
            failure = {"failure_code": str(failure_code)[:120], "runtime_convergence": "uncertain"}
            if failure_code == "qualification_interrupted":
                failure["interruption"] = {
                    "status": "INTERRUPTED",
                    "after_phase": str(os.environ.get("POCKETLAB_QUALIFICATION_INTERRUPT_AFTER") or "")[:80],
                    "restart_reconciliation_required": True,
                    "sanitized": True,
                }
            details = getattr(exc, "details", None)
            if isinstance(details, dict) and details:
                failure["owner_failure"] = details
            elif getattr(adapter, "last_owner_failure", None):
                failure["owner_failure"] = adapter.last_owner_failure
            else:
                # Preserve the bounded exception class/message when a native
                # filesystem, SQLite or subprocess boundary fails outside the
                # adapter's structured owner error path.  Without this, the
                # resumable controller can only report
                # ``promotion_owner_invalid_output`` and loses the actionable
                # reason needed to diagnose a failed isolated cutover.  The
                # sanitizer removes run/repository paths and credential-like
                # diagnostics before the journal is persisted.
                failure["owner_failure"] = _runtime_owner_exception_details(exc, root)
            failure["cutover_observed"] = cutover_observed
            controller._journal({"phase": "manual_recovery_required", "status": "blocked", **failure})
            # Before the active pointer/database changes, the failed claim can
            # be finalized in-place because the database is still the
            # admitted baseline.  Once the live cutover has been observed,
            # writing the failure disposition here would change the promoted
            # database after its journaled digest.  Recovery must first prove
            # that no untrusted newer write appeared; it then finalizes the
            # restored claim as part of the recovery owner transaction.
            if claimed and not finalized and not cutover_observed:
                try:
                    execution.finish_cutover(grant_id, auth["authorization_digest"], rehearsed=False)
                except Exception:
                    controller._journal({"grant_finalization": "reconciliation_required"})
            elif claimed and not finalized and cutover_observed:
                controller._journal({
                    "grant_finalization": "deferred_to_recovery",
                    "grant_finalization_status": "pending",
                })
            raise


def _finalize_recovered_claim(*, execution, controller, native, database_path,
                              grant_id, authorization_sha256):
    """Close a failed cutover claim only after checkpoint recovery.

    The promoted database digest is the newer-write fence.  Keeping this
    owner write after that fence has been checked prevents the recovery path
    from confusing its own failure finalization with an untrusted concurrent
    write.
    """
    finalization = execution.finish_cutover(
        grant_id,
        authorization_sha256,
        rehearsed=False,
    )
    if finalization != "failed":
        raise PermissionError("recovery_grant_finalization_invalid")
    evidence = {
        "status": "failed_grant_finalized",
        "grant_id_present": bool(grant_id),
        "database_sha256": native._sha256(database_path()),
        "sanitized": True,
    }
    controller._journal({
        "grant_finalization": "completed_after_recovery",
        "grant_finalization_status": finalization,
        "grant_finalization_evidence": evidence,
    })
    return evidence


def recover_live(*, journal, recovery_authorization, recovery_public_key,
                 candidate_sha, current_sha, device_id, binding, confirm_recovery):
    """Run the separately authorized live recovery owner after restart."""
    native, execution, trust, preflight, package, q, database_path, read_connection = _runtime()
    if not confirm_recovery:
        raise PermissionError("recovery_confirmation_required")
    journal = Path(journal).expanduser().resolve(strict=True)
    expected_root = (execution.state_root() / "backend-runtime" / "promotions").resolve(strict=True)
    try:
        journal.relative_to(expected_root)
    except ValueError as exc:
        raise PermissionError("recovery_journal_scope_invalid") from exc
    payload = native._read_json(journal, label="coordinated live recovery journal")
    grant_id = str(payload.get("grant_id") or "")
    root = _workspace(execution, q, grant_id)
    doc = native._read_json(root / "preflight.json", label="coordinated recovery checkpoint")
    scope = doc.get("scope") if isinstance(doc.get("scope"), dict) else {}
    # Recovery must not fall back to an executor-selected key for a machine grant.
    with read_connection() as conn:
        row = (conn.execute("SELECT binding_json FROM lite_lifecycle_release_execution WHERE grant_id=?", (grant_id,)).fetchone()
               if execution._execution_table_available(conn) else None)
    if row is not None:
        from api_fastapi.services.qualification_host_policy import recovery_pin
        recovery_pin(json.loads(row["binding_json"]), native._sha256(recovery_public_key))
    elif os.environ.get("POCKETLAB_HARNESS_BOOTSTRAP_PROFILE") == "runtime-qualifier":
        raise PermissionError("qualification_machine_recovery_binding_unproved")
    candidate_release = payload.get("candidate_release_root")
    runtime_root = Path(str(candidate_release)).expanduser().resolve(strict=False) if candidate_release else binding["runtime_root"]
    try:
        runtime_root.relative_to(q.root().resolve(strict=True))
    except ValueError as exc:
        raise PermissionError("recovery_runtime_scope_invalid") from exc
    if not runtime_root.is_dir() or runtime_root.is_symlink():
        raise PermissionError("recovery_runtime_unavailable")
    assets = root / "candidate-assets"
    policy_source_dir = root / "source" / "security" / "policies" / "opa" / "pocketlab"
    adapter = LiveQualificationServiceAdapter(native, binding, scope, assets, runtime_root,
        previous_pwa_target=payload.get("previous_pwa_target"),
        previous_opa_target=payload.get("previous_opa_target"),
        policy_source_dir=policy_source_dir,
        artifact_sha256=payload.get("backend_artifact_sha256"),
    )
    contract = [{"version": item["version"], "name": item["name"], "checksum": item["checksum"]}
        for item in (doc.get("migration_contract") or [])]
    inputs = native.PromotionInputs(execution.state_root(), database_path(), runtime_root,
        str(candidate_sha), str(current_sha), str(device_id), str(payload.get("backend_artifact_sha256") or scope.get("source_sha256") or "0" * 64),
        {}, {}, {"migration_contract": contract}, "0" * 64,
        assets / package.SOURCE_ASSET)
    controller = native.PromotionController.for_existing_journal(inputs, adapter, journal)
    result = controller.recover(
        recovery_authorization=Path(recovery_authorization),
        recovery_public_key=Path(recovery_public_key),
        confirm_recovery=True,
    )
    if result.get("status") != "rolled_back":
        return result
    # Current native recovery finalizes a live interrupted claim before it
    # restores the baseline checkpoint.  Keep the legacy post-restore helper
    # only for journals created before that hook existed; calling it again on
    # the restored baseline would incorrectly report a missing claim.
    if isinstance(result.get("grant_finalization"), dict):
        return result

    # The live cutover path deliberately defers failed-grant finalization
    # until after recovery has restored the immutable checkpoint.  This keeps
    # the pre-recovery database digest a meaningful newer-write fence.  The
    # restored checkpoint contains the cutover claim, so the recovery owner
    # can now close that claim without overwriting an untrusted post-cutover
    # write.
    os.environ["POCKETLAB_PROCESS_ROLE"] = "coordinated-promotion-controller"
    authorization_sha256 = str(payload.get("authorization_digest") or "")
    try:
        finalization_evidence = _finalize_recovered_claim(
            execution=execution,
            controller=controller,
            native=native,
            database_path=database_path,
            grant_id=grant_id,
            authorization_sha256=authorization_sha256,
        )
        result["grant_finalization"] = finalization_evidence
        return result
    except Exception as exc:
        controller._journal({
            "phase": "manual_recovery_required",
            "status": "blocked",
            "failure_code": "recovery_grant_finalization_failed",
            "grant_finalization": "reconciliation_required",
        })
        raise PermissionError("recovery_grant_finalization_failed") from exc


def recover_live_from_cli(*, journal, recovery_authorization, recovery_public_key,
                          candidate_sha, current_sha, device_id, confirm_recovery):
    _native, _execution, _trust, _preflight, _package, q, database_path, _read_connection = _runtime()
    binding = _live_binding(q, database_path())
    if binding is None:
        raise PermissionError("coordinated_live_qualification_required")
    return recover_live(journal=journal, recovery_authorization=recovery_authorization,
        recovery_public_key=recovery_public_key, candidate_sha=candidate_sha,
        current_sha=current_sha, device_id=device_id, binding=binding,
        confirm_recovery=confirm_recovery)


def activate(grant_id,*,authorization,promotion_public_key,recovery_authorization,recovery_public_key,confirm_cutover):
    native,execution,trust,preflight,package,q,database_path,read_connection = _runtime()
    if not confirm_cutover or not execution.gate():
        raise PermissionError("explicit_isolated_cutover_required")
    live = _live_binding(q, database_path())
    if live is not None:
        return _live_activate(grant_id, authorization=authorization,
            promotion_public_key=promotion_public_key,
            recovery_authorization=recovery_authorization,
            recovery_public_key=recovery_public_key,
            confirm_cutover=confirm_cutover, binding=live)
    from cryptography.hazmat.primitives import serialization
    pk = _pin(native,promotion_public_key,"POCKETLAB_RELEASE_PROMOTION_KEY_SHA256")
    rk = _pin(native,recovery_public_key,"POCKETLAB_RELEASE_RECOVERY_KEY_SHA256")
    if pk.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)==rk.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw):
        raise PermissionError("independent_recovery_key_required")
    root = _workspace(execution,q,grant_id)
    with native._FileLock(execution.state_root()/"backend-runtime"/"promotion.lock"):
        with read_connection() as conn:
            row,scope = execution.current(conn,grant_id,states=("prepared",))
        doc = native._read_json(root/"preflight.json",label="coordinated checkpoint")
        directory, handoff = execution.read_handoff(grant_id,row["handoff_sha256"])
        if (doc["scope"]!=scope or doc["handoff_sha256"]!=row["handoff_sha256"]
                or handoff["scope"]!=scope or doc["grant_id"]!=grant_id
                or doc["checkpoint_sha256"]!=native._sha256(root/"checkpoint.sqlite3")
                or doc["source_tree_sha256"]!=_tree_digest(root/"source",native)
                or doc["frontend_tree_sha256"]!=_tree_digest(root/"frontend",native)):
            raise PermissionError("coordinated_checkpoint_changed")
        # This signed contract is a rehearsal-only external authorization,
        # bound to exact handoff, checkpoint, source and frontend tree.
        device = "qualification-"+os.environ["POCKETLAB_QUALIFICATION_RUN_ID"]
        expected = {"candidate_sha":scope["source_commit"],"current_production_sha":scope["baseline_commit"],
            "target_device_id":device,"target_schema":scope["target_schema"],"artifact_sha256":scope["source_sha256"],
            "backup_receipt_sha256":doc["checkpoint_sha256"],"restore_receipt_sha256":doc["checkpoint_sha256"],
            "preflight_sha256":native._sha256(root/"preflight.json")}
        auth = native.verify_authorization(authorization,expected=expected,public_key=promotion_public_key)
        inputs = native.PromotionInputs(execution.state_root(),database_path(),root/"source",scope["source_commit"],
            scope["baseline_commit"],device,scope["source_sha256"],{}, {}, {},expected["preflight_sha256"])
        controller = native.PromotionController(inputs,native.SimulationAdapter())
        recovery_expected = {"candidate_sha":scope["source_commit"],"current_production_sha":scope["baseline_commit"],
            "target_device_id":device,"checkpoint_sha256":doc["checkpoint_sha256"]}
        recovery_digest = controller._verify_recovery(recovery_authorization,recovery_public_key,recovery_expected)
        if native.reconcile_promotions(execution.state_root())["status"]!="stable":
            raise PermissionError("unresolved_promotion_journal")
        from api_fastapi.services.lite_lifecycle_policy_execution import prove_loaded
        if not prove_loaded(scope["policy_baseline"]):
            raise PermissionError("loaded_policy_identity_unproved")
        os.environ["POCKETLAB_PROCESS_ROLE"]="coordinated-promotion-controller"
        controller._journal({"phase":"admitted","status":"running","mode":"offline_qualification",
            "grant_id":grant_id,"handoff_sha256":row["handoff_sha256"],"checkpoint_sha256":doc["checkpoint_sha256"],
            "authorization_digest":auth["authorization_digest"],"recovery_authorization_digest":recovery_digest,
            "candidate_sha":scope["source_commit"],"current_production_sha":scope["baseline_commit"]})
        claimed = False
        finalized = False
        try:
            controller._consume_once("promotion",auth["authorization_digest"])
            execution.claim_cutover(grant_id,row["handoff_sha256"],auth["authorization_digest"])
            claimed = True
            from api_fastapi.db.migrations import discover_migrations
            contract = [{"version":m.version,"name":m.name,"checksum":m.checksum}
                        for m in discover_migrations(root/"source"/package.MIGRATION_PREFIX)]
            if native._sha256_bytes(native._canonical(contract))!=doc["contract_sha256"]:
                raise PermissionError("coordinated_migration_contract_changed")
            target = root/"generation"
            target.mkdir(mode=0o700,exist_ok=False)
            database = target/"database.sqlite3"
            native._copy_sqlite_backup(root/"checkpoint.sqlite3",database)
            migration = _migrate_copy(database,root/"source",contract,scope,native)
            controller._journal({"phase":"database_staged","status":"running","database_sha256":migration["sha256"]})
            # One atomic generation manifest makes the coordinated offline
            # state visible. The production pointers are never changed.
            generation = {"schema_version":1,"source_commit":scope["source_commit"],
                "frontend_sha256":scope["frontend_sha256"],"native_tree_sha256":doc["source_tree_sha256"],
                "policy_revision":scope["policy_baseline"],"schema":scope["target_schema"],
                "database_sha256":migration["sha256"],"handoff_sha256":row["handoff_sha256"],
                "production_execution":False,"runtime_convergence":"not_exercised"}
            with read_connection() as conn:
                current,_ = execution.current(conn,grant_id,states=("cutover_claimed",))
                if current["cutover_authorization_sha256"]!=auth["authorization_digest"]:
                    raise PermissionError("cutover_authority_changed")
            controller._journal({"phase":"cutover_started","status":"running"})
            native._atomic_json(root/"active-generation.json",generation,redact=False)
            if native._read_json(root/"active-generation.json",label="offline generation")!=generation:
                raise PermissionError("coordinated_generation_unproved")
            disposition = execution.finish_cutover(grant_id,auth["authorization_digest"],rehearsed=True)
            finalized = True
            if disposition != "rehearsed":
                raise PermissionError("cutover_authority_changed_at_completion")
            controller._journal({"phase":"committed","status":"rehearsed","runtime_convergence":"not_exercised"})
            return {"status":"rehearsed","generation":generation,"production_execution":False}
        except Exception:
            # Never overwrite any running database. Retain the immutable
            # checkpoint and partial generation for explicit reconciliation.
            controller._journal({"phase":"manual_recovery_required","status":"blocked",
                "failure_code":"coordinated_offline_cutover_failed"})
            if claimed and not finalized:
                # Keep the original failure and durable blocked journal even
                # if concurrent authority or database changes prevent recording.
                try:
                    execution.finish_cutover(grant_id,auth["authorization_digest"],rehearsed=False)
                except Exception:
                    controller._journal({"grant_finalization":"reconciliation_required"})
            raise
