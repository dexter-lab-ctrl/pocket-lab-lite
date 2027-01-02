"""R03 fixture-only recovery and reservation crash boundaries; no producer launch."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import shutil
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_admission as admission
import dev_storage_browser as browser
import dev_storage_browser_recovery as owner
import dev_storage_child_session as children
import dev_storage_fs as fs
import dev_storage_policy as p
import dev_storage_p5_recovery as recovery
import dev_storage_reservation as reservation
import dev_storage_r02_measurement as r02
from dev_storage_receipts import atomic_record, record

AT = "2026-12-25T08:00:00Z"
BOOT = "d" * 64
SOURCE = "a" * 40
TICKS = 12345


def slot(root):
    return root / reservation.DOMAIN / reservation.SLOT


def read_slot(root):
    return p.decode(slot(root).read_bytes())


def overwrite(path, value):
    """Fixture-only corruption/substitution; never a production writer."""
    path.write_bytes(p.canonical(value) + b"\n")


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    for name in ("POCKETLAB_P4_STANDARD_RESERVATION", "POCKETLAB_P4_REAL_CASE",
                 "POCKETLAB_DEV_TMPDIR", "POCKETLAB_P4_QUALIFICATION_TMPDIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    monkeypatch.setattr(reservation, "LocalObservation", lambda *a: None)
    monkeypatch.setattr(reservation, "reject_tracked", lambda *a: None)
    monkeypatch.setattr(browser, "reject_tracked", lambda *a: None)
    monkeypatch.setattr(reservation, "git", lambda *a: SOURCE)
    monkeypatch.setattr(browser, "_git_identity", lambda *a: {"head_sha": SOURCE})
    monkeypatch.setattr(reservation, "now_utc", lambda: AT)
    monkeypatch.setattr(browser, "now_utc", lambda: AT)
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    monkeypatch.setattr(children, "boot_identity", lambda: BOOT)
    monkeypatch.setattr(children, "process", lambda pid: {"pid": pid, "start_ticks": TICKS, "zombie": False})
    monkeypatch.setattr(browser, "_process_identity", lambda pid: {"start_identity": f"proc-start:{TICKS}"})
    return tmp_path


def child_receipt(owned, code):
    start = {"schema_version": children.VERSION, "record_type": "start",
             "run_id": owned.name, "pid": 1234, "start_ticks": 123,
             "boot": BOOT, "at": AT}
    end = {"schema_version": children.VERSION, "record_type": "terminal",
           "run_id": owned.name, "start_digest": p.digest(start), "at": AT,
           "exit_code": code, "state": "contained_quiescent",
           "remaining": 0, "reference_complete": False}
    with fs.absolute_dir(owned) as fd:
        atomic_record(fd, children.START, start, schema="p4-child-session")
        atomic_record(fd, children.END, end, schema="p4-child-session")
    return p.digest(end)


def interrupted(workspace, monkeypatch, *, code=0, stopped=True):
    def crash(*a, **kw):
        raise OSError("fixture interruption before settlement")
    with monkeypatch.context() as m:
        m.setattr(admission, "complete", crash)
        with pytest.raises(OSError, match="fixture interruption"):
            with browser.managed_run(workspace) as (owned, result):
                result.update(exit_code=code, child_terminal_digest=child_receipt(owned, code))
    value = read_slot(workspace)
    assert value["state"] == "active"
    assert (owned / owner.READY).is_file()
    if stopped:
        monkeypatch.setattr(children, "process", lambda pid: None)
    return value, owned


def test_status_absent_and_legacy_are_read_only(workspace):
    assert recovery.inspect(workspace)["status"] == "none"
    assert not (workspace / ".pocketlab-dev").exists()
    old = reservation.reserve(workspace, "docs", [workspace / "scratch"], scope="legacy")
    before = slot(workspace).read_bytes()
    assert recovery.inspect(workspace)["reason_codes"] == ["P5_R03_LEGACY_OR_UNSUPPORTED"]
    assert recovery.reconcile(workspace, old["reservation_id"])["status"] == "unresolved"
    assert slot(workspace).read_bytes() == before


@pytest.mark.parametrize("code", [0, 7])
def test_exact_owner_terminal_replay_preserves_outcome_and_artifacts(workspace, monkeypatch, code):
    value, owned = interrupted(workspace, monkeypatch, code=code)
    protected = owned / "reports" / "preserve.txt"
    protected.write_text("fixture evidence")
    unrelated = workspace / "unrelated"
    unrelated.write_text("unrelated")
    notifications = []
    monkeypatch.setattr(admission, "notify_many", lambda root, *names: notifications.append(names))
    before = slot(workspace).read_bytes()
    assert recovery.inspect(workspace)["status"] == "terminal_ready"
    assert slot(workspace).read_bytes() == before and not notifications
    outcome = "success" if code == 0 else "failed"
    first = recovery.reconcile(workspace, value["reservation_id"])
    assert first["status"] == "completed" and first["producer_outcome"] == outcome
    assert first["execution_authorization"] is False
    final = read_slot(workspace)
    assert final["terminal_digest"] == p.digest(p.decode((owned / "terminal.json").read_bytes()))
    assert final["recovery"] == value["recovery"]
    assert recovery.reconcile(workspace, value["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    assert read_slot(workspace) == final
    assert notifications == [("browser", "browser-summaries", "browser-report-trees")]
    assert protected.read_text() == "fixture evidence" and unrelated.read_text() == "unrelated"
    assert not (workspace / ".pocketlab-dev/storage-p5/accounting").exists()


def test_c6_reconciliation_with_r02_keeps_output_settlement_and_next_admission(workspace, monkeypatch):
    """R02 sampling must not change the R03 interruption boundary or replay."""
    monkeypatch.setattr(p, "ROOT", workspace)
    monkeypatch.setattr(r02.capacity, "workspace_observation", lambda root, at: {
        "platform": "linux", "observed_at": at,
        "source": {"free_bytes": 200 * 1024**3, "inode_total": 3_000_000, "inode_free": 2_000_000,
                    "measurement_status": "current", "confidence": "verified"},
        "guest": None, "physical_host": None, "physical_host_status": "not_applicable",
        "physical_host_error": None, "complete": True,
    })

    def interrupt_after_measurement(root, producer, reservation_value, terminal, *, scope, stage, paths):
        measurement = admission._observe_r02(root, producer, reservation_value, paths,
                                             scope=scope, stage=stage, event="terminal")
        reservation.recheck(root, producer, reservation_value["reservation_id"], paths,
                            scope=scope, stage=stage, measurement=measurement)
        raise OSError("fixture interruption immediately before R03 settlement")

    with monkeypatch.context() as m:
        m.setattr(admission, "complete", interrupt_after_measurement)
        with pytest.raises(OSError, match="immediately before R03 settlement"):
            with browser.managed_run(workspace) as (owned, result):
                result.update(exit_code=0, child_terminal_digest=child_receipt(owned, 0))

    monkeypatch.setattr(children, "process", lambda pid: None)
    r03_before = read_slot(workspace)
    r02_slot = workspace / r02.DOMAIN / r02.SLOT
    telemetry = p.decode(r02_slot.read_bytes())
    assert telemetry["reservation_id"] == r03_before["reservation_id"]
    assert telemetry["event"] == "terminal"
    assert telemetry["current"]["allocated_bytes"] is not None
    assert telemetry["current"]["unique_inodes"] is not None
    output_before = {path.relative_to(owned).as_posix(): path.read_bytes()
                     for path in owned.rglob("*") if path.is_file()}
    first = recovery.reconcile(workspace, r03_before["reservation_id"])
    assert first["status"] == "completed"
    settled = read_slot(workspace)
    assert settled["terminal_digest"] == p.digest(p.decode((owned / "terminal.json").read_bytes()))
    output_after_first = {path.relative_to(owned).as_posix(): path.read_bytes()
                          for path in owned.rglob("*") if path.is_file()}
    assert output_after_first == output_before

    slot_after_first = slot(workspace).read_bytes()
    second = recovery.reconcile(workspace, r03_before["reservation_id"])
    assert second["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    assert slot(workspace).read_bytes() == slot_after_first
    output_after_second = {path.relative_to(owned).as_posix(): path.read_bytes()
                           for path in owned.rglob("*") if path.is_file()}
    assert output_after_second == output_before

    next_root = workspace / "next-run"
    next_root.mkdir()
    next_reservation = admission.require_if_selected(
        workspace, "browser", [next_root], scope="next-run", recovery=False)
    assert next_reservation["reservation_created"] is True
    assert next_reservation["reservation_id"] != r03_before["reservation_id"]
    admission.complete(workspace, "browser", next_reservation,
                       {"run_id": "next-run", "outcome": "success"},
                       scope="next-run")
    assert read_slot(workspace)["state"] == "completed"


def test_package_owner_binding_allows_shared_releases_parent(workspace):
    """The package namespace is private even when its locator parent is shared."""
    from dev_storage_authority import workspace_identity

    run = "a" * 32
    namespace = workspace / ".pocketlab-dev" / "releases" / "p4-developer-packages"
    row = reservation.reserve(workspace, "source-package", [namespace], scope=run, recovery=True)
    namespace.mkdir(mode=0o700, parents=True)
    namespace.chmod(0o700)
    (namespace.parent).chmod(0o755)
    run_root = namespace / run
    run_root.mkdir(mode=0o700)
    with fs.absolute_dir(workspace) as repo_fd:
        with fs.relative_dir(repo_fd, ".pocketlab-dev/releases/p4-developer-packages") as ns:
            with fs.relative_dir(ns, run, private=True) as owned:
                owner = {"schema_version": "pocketlab-lite.p4-developer-package/v1",
                         "record_type": "owner", "producer_id": "source-packaging", "run_id": run,
                         "workspace": workspace_identity(workspace, repo_fd),
                         "root_identity": p.digest(fs.identity(owned)), "source_commit": SOURCE,
                         "source_tree": SOURCE, "created_at": AT,
                         "artifact_class": "developer-source-package", "promotion_supported": False,
                         "reference_complete": False, "execution_authorization": False}
                atomic_record(owned, "owner.json", owner, schema="p4-developer-package")

    bound = recovery.bind_owner(workspace, row["reservation_id"], run, producer="source-package")

    assert bound["recovery"]["owner_digest"] == p.digest(owner)
    assert (namespace.parent.stat().st_mode & 0o777) == 0o755


def test_normal_browser_settlement_uses_same_owner_boundary(workspace):
    with browser.managed_run(workspace) as (owned, result):
        result.update(exit_code=0, child_terminal_digest=child_receipt(owned, 0))
    assert read_slot(workspace)["state"] == "completed"
    assert (owned / owner.READY).is_file()


def test_advisory_r02_failure_does_not_strand_r03_settlement(workspace, monkeypatch):
    """A failed sample falls back to full peak while R03 still settles normally."""
    def unavailable(*args, **kwargs):
        raise OSError("fixture advisory observer failure")

    monkeypatch.setattr(r02, "observe", unavailable)
    with browser.managed_run(workspace) as (owned, result):
        result.update(exit_code=0, child_terminal_digest=child_receipt(owned, 0))
    settled = read_slot(workspace)
    assert settled["state"] == "completed"
    assert (owned / owner.READY).is_file()
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.reconcile(workspace, settled["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]


def test_live_wrapper_and_boot_pid_ambiguity_fail_closed(workspace, monkeypatch):
    value, _ = interrupted(workspace, monkeypatch, stopped=False)
    token = value["reservation_id"]
    assert recovery.inspect(workspace)["status"] == "active"
    assert recovery.reconcile(workspace, token)["reason_codes"] == ["P5_R03_WRAPPER_ACTIVE"]
    monkeypatch.setattr(children, "process", lambda pid: {"start_ticks": TICKS + 1, "zombie": False})
    assert recovery.inspect(workspace)["reason_codes"] == ["P5_R03_PID_REUSED"]
    monkeypatch.setattr(children, "boot_identity", lambda: "e" * 64)
    assert recovery.reconcile(workspace, token)["reason_codes"] == ["P5_R03_BOOT_CHANGED"]
    assert read_slot(workspace)["state"] == "active"


def test_stopped_incomplete_requires_drain_and_never_settles(workspace, monkeypatch):
    value, owned = interrupted(workspace, monkeypatch)
    (owned / owner.READY).unlink()
    assert recovery.inspect(workspace)["status"] == "stopped_incomplete"
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    (owned / children.END).unlink()
    assert recovery.inspect(workspace)["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"


@pytest.mark.parametrize("key, replacement", [
    ("run_id", "f" * 32), ("owner_digest", "f" * 64),
    ("producer_id", "source-packaging"), ("exit_code", 9),
    ("child_terminal_digest", "f" * 64),
])
def test_wrong_or_conflicting_terminal_never_settles(workspace, monkeypatch, key, replacement):
    value, owned = interrupted(workspace, monkeypatch)
    path = owned / "terminal.json"
    terminal = p.decode(path.read_bytes())
    terminal[key] = replacement
    overwrite(path, terminal)
    assert recovery.inspect(workspace)["status"] == "unresolved"
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"


@pytest.mark.parametrize("key, replacement", [
    ("workspace", "f" * 64), ("scope", "f" * 64),
    ("source_head", "f" * 40), ("source_tree", "f" * 40),
    ("policy_digest", "f" * 64), ("paths", "f" * 64),
    ("reservation_id", "f" * 32),
])
def test_reservation_binding_changes_never_settle(workspace, monkeypatch, key, replacement):
    value, _ = interrupted(workspace, monkeypatch)
    token = value["reservation_id"]
    overwrite(slot(workspace), {**value, key: replacement})
    assert recovery.reconcile(workspace, token)["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "root_substitution", "mount_boundary"])
def test_owner_filesystem_custody(workspace, monkeypatch, kind):
    value, owned = interrupted(workspace, monkeypatch)
    path = owned / "terminal.json"
    if kind == "root_substitution":
        original = owned.with_name(owned.name + "-original")
        owned.rename(original)
        shutil.copytree(original, owned)
    elif kind == "mount_boundary":
        real_mount = fs.mount_id
        target_inode = owned.stat().st_ino
        monkeypatch.setattr(fs, "mount_id", lambda fd: real_mount(fd) + 1
                            if os.fstat(fd).st_ino == target_inode else real_mount(fd))
    else:
        original = owned / "terminal-preserved"
        path.rename(original)
        if kind == "symlink":
            path.symlink_to(original.name)
        else:
            os.link(original, path)
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"


def test_interrupted_slot_publication_reuses_only_exact_pending_record(workspace, monkeypatch):
    value, owned = interrupted(workspace, monkeypatch)
    def crash(fd, next_value):
        atomic_record(fd, recovery.PENDING, next_value, limit=32768)
        raise OSError("fixture crash before replacement")
    with monkeypatch.context() as m:
        m.setattr(reservation, "publish", crash)
        assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"
    assert recovery.inspect(workspace)["status"] == "terminal_ready"
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "completed"
    assert not (slot(workspace).parent / recovery.PENDING).exists()
    assert recovery.reconcile(workspace, value["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]


def test_conflicting_pending_and_partial_publication_preserved(workspace, monkeypatch):
    value, _ = interrupted(workspace, monkeypatch)
    with fs.absolute_dir(slot(workspace).parent) as fd:
        atomic_record(fd, recovery.PENDING, value)
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    pending = slot(workspace).parent / recovery.PENDING
    assert pending.is_file()
    pending.rename(slot(workspace).parent / ".partial-fixture")
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"


def test_after_replacement_interruption_and_conflicting_replay(workspace, monkeypatch):
    value, owned = interrupted(workspace, monkeypatch)
    real_publish = reservation.publish
    def crash(fd, next_value):
        real_publish(fd, next_value)
        raise OSError("fixture crash after durable replacement")
    with monkeypatch.context() as m:
        m.setattr(reservation, "publish", crash)
        assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "completed"
    assert recovery.reconcile(workspace, value["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    final = slot(workspace).read_bytes()
    (owned / owner.READY).unlink()
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    assert slot(workspace).read_bytes() == final


def test_concurrent_attempts_settle_only_once(workspace, monkeypatch):
    value, _ = interrupted(workspace, monkeypatch)
    token = value["reservation_id"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda _: recovery.reconcile(workspace, token), range(2)))
    assert sum(row["reason_codes"] == ["P5_R03_SETTLED"] for row in rows) == 1
    assert recovery.reconcile(workspace, token)["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    assert read_slot(workspace)["state"] == "completed"


def test_p3_and_p4_interlocks_and_no_admission_bypass(workspace, monkeypatch):
    value, _ = interrupted(workspace, monkeypatch)
    token = value["reservation_id"]
    with pytest.raises(p.PolicyError, match="P5_RESERVATION_UNRESOLVED"):
        reservation.reserve(workspace, "docs", [workspace / "scratch"])
    with monkeypatch.context() as m:
        def blocked(*a):
            raise p.PolicyError("P3_RECOVERY_REQUIRED")
        m.setattr(reservation, "fence_p3", blocked)
        assert recovery.reconcile(workspace, token)["reason_codes"] == ["P3_RECOVERY_REQUIRED"]
    monkeypatch.setenv("POCKETLAB_P4_STANDARD_RESERVATION", "fixture")
    assert recovery.reconcile(workspace, token)["reason_codes"] == ["P5_R03_P4_OWNER_REQUIRED"]
    assert read_slot(workspace)["state"] == "active"


def test_schema_legacy_and_recovery_route_are_distinct(workspace, monkeypatch):
    value, _ = interrupted(workspace, monkeypatch)
    p.validate_schema("p5-producer-reservation", value)
    legacy = {k: v for k, v in value.items() if k != "recovery"}
    p.validate_schema("p5-producer-reservation", legacy)
    with pytest.raises(p.PolicyError):
        p.validate_schema("p5-producer-reservation", {**value, "producer": "docs"})
    with pytest.raises(p.PolicyError, match="P5_R03_DESCRIPTOR_INVALID"):
        recovery.validate_descriptor({**value, "recovery": {**value["recovery"], "root_digest": None}})


def test_unbound_and_unsupported_descriptors_remain_active(workspace, monkeypatch):
    run = "b" * 32
    first = reservation.reserve(workspace, "browser", [workspace / "scratch"],
                                scope=run, recovery=True)
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.inspect(workspace)["reason_codes"] == ["P5_R03_OWNER_BINDING_MISSING"]
    assert recovery.reconcile(workspace, first["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"


def test_normal_callback_cannot_substitute_caller_terminal(workspace, monkeypatch):
    value, owned = interrupted(workspace, monkeypatch, stopped=False)
    fake = p.decode((owned / "terminal.json").read_bytes())
    fake["exit_code"] = 99
    with pytest.raises(p.PolicyError, match="P5_R03_TERMINAL_CONFLICT"):
        reservation.complete(workspace, "browser", value["reservation_id"], fake,
                             scope=owned.name)
    assert read_slot(workspace)["state"] == "active"


def test_stopped_interrupted_owner_receipt_is_not_terminal_authority(workspace, monkeypatch):
    value, owned = interrupted(workspace, monkeypatch)
    (owned / owner.READY).unlink()
    path = owned / "terminal.json"
    terminal = p.decode(path.read_bytes())
    terminal.update(outcome="interrupted", exit_code=None)
    overwrite(path, terminal)
    assert recovery.inspect(workspace)["status"] == "stopped_incomplete"
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace)["state"] == "active"


def test_status_schema_and_private_detail_boundary(workspace, monkeypatch):
    p.validate_schema("p5-r03-recovery-status", recovery.inspect(workspace))
    value, owned = interrupted(workspace, monkeypatch)
    row = recovery.inspect(workspace)
    p.validate_schema("p5-r03-recovery-status", row)
    assert set(row) == {"status", "reason_codes", "next_action",
                        "execution_authorization", "reservation_id",
                        "producer_id", "reservation_state", "producer_outcome"}
    encoded = p.canonical(row)
    assert str(owned).encode() not in encoded and BOOT.encode() not in encoded
    result = recovery.reconcile(workspace, value["reservation_id"])
    p.validate_schema("p5-r03-recovery-status", result)
    assert result["status"] == "completed"


def test_r03_reason_registry_matches_source():
    import re
    schema = p.load_json(p.CONTRACT / "p5-r03-recovery-status.schema.json")
    known = set(schema["$defs"]["r03_reason_code"]["enum"])
    sources = (ROOT / "scripts/dev/lite/dev_storage_p5_recovery.py",
               ROOT / "scripts/dev/lite/dev_storage_browser_recovery.py",
               ROOT / "scripts/dev/lite/dev_storage_artifact_recovery.py",
               ROOT / "scripts/dev/lite/dev_storage_docs_recovery.py",
               ROOT / "scripts/dev/lite/dev_storage_release_recovery.py",
               ROOT / "scripts/dev/lite/dev_storage_admission.py",
               ROOT / "scripts/dev/lite/dev_storage_p5_abandonment.py",
               ROOT / "scripts/dev/lite/dev_storage_runtime_recovery.py",
               ROOT / "scripts/dev/lite/dev_storage_controller_recovery.py")
    discovered = set()
    for path in sources:
        discovered.update(re.findall(r'"(P5_R03_[A-Z0-9_]+)"', path.read_text()))
    assert known == discovered


# Phase B: fixture-only owner evidence. No actual producer is started.
@pytest.mark.parametrize("producer,scope,route", [
    ("browser", "b" * 32, "browser-owner/v1"),
    ("docs", "b" * 32, "docs-owner/v1"),
    ("source-package", "b" * 32, "package-owner/v1"),
    ("cache-generation", "b" * 32, "cache-owner/v1"),
    ("coordinated-runtime", "b" * 24, "runtime-owner/v1"),
    ("qualification-controller", "b" * 24, "controller-owner/v1"),
    ("release-dry-run", ["fixture-1", BOOT, 1234, TICKS], "release-owner/v1"),
])
def test_phase_b_closed_producer_routes(workspace, monkeypatch, producer, scope, route):
    monkeypatch.setattr(recovery, "wrapper_authorized", lambda value: True)
    row = reservation.reserve(workspace, producer, [workspace / "scratch"],
                              scope=scope, recovery=True)
    value = read_slot(workspace)
    assert value["recovery"]["route"] == route
    assert recovery.invocation_scope(value["recovery"]) == scope
    assert recovery.adapter(value, workspace) is not None
    p.validate_schema("p5-producer-reservation", value)
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.reconcile(workspace, row["reservation_id"])["status"] == "unresolved"
    assert read_slot(workspace) == value


def test_phase_b_browser_interrupted_receipt_explicit_only(workspace, monkeypatch):
    value, owned = interrupted(workspace, monkeypatch, code=7)
    (owned / owner.READY).unlink()
    path = owned / "terminal.json"
    terminal = p.decode(path.read_bytes())
    terminal.update(outcome="interrupted", exit_code=None)
    overwrite(path, terminal)
    original = path.read_bytes()
    assert recovery.inspect(workspace)["status"] == "stopped_incomplete"
    assert recovery.reconcile(workspace, value["reservation_id"])["status"] == "unresolved"
    row = recovery.reconcile(workspace, value["reservation_id"], finalize_incomplete=True)
    assert row["status"] == "completed" and row["producer_outcome"] == "interrupted"
    assert path.read_bytes() == original
    assert recovery.reconcile(workspace, value["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]


@pytest.mark.parametrize("producer,method", [
    ("source-package", None), ("cache-generation", "github-release"),
    ("cache-generation", "pypi-venv"),
])
def test_phase_b_artifact_incomplete_owner_and_terminal_never_settle(workspace, monkeypatch, producer, method):
    import dev_storage_artifact_recovery as artifacts
    import dev_storage_cache_payload as cache
    run = "b" * 32
    row = reservation.reserve(workspace, producer, [workspace / "scratch"], scope=run, recovery=True)
    value = read_slot(workspace)
    adapter = recovery.adapter(value, workspace)
    owned = workspace / adapter.namespace / run
    with fs.absolute_dir(workspace) as repo, fs.relative_dir(repo, adapter.namespace + "/" + run, create=True, private=True) as fd:
        body = {"record_type": "owner", "producer_id": value["producer_id"], "run_id": run,
                "workspace": value["workspace"], "root_identity": p.digest(fs.identity(fd)),
                "created_at": AT, "reference_complete": False, "execution_authorization": False}
        if producer == "source-package":
            body.update(schema_version="pocketlab-lite.p4-developer-package/v1",
                        source_commit=SOURCE, source_tree=SOURCE,
                        artifact_class="developer-source-package", promotion_supported=False)
        else:
            monkeypatch.setattr(cache, "tool_for", lambda owner: {})
            body.update(schema_version="pocketlab-lite.p4-cache-generation/v2" if method == "pypi-venv"
                        else "pocketlab-lite.p4-cache-generation/v1", tool_id="fixture", version="1",
                        architecture="amd64", tool_contract_digest="a" * 64)
            if method == "pypi-venv":
                body["method"] = method
        atomic_record(fd, "owner.json", body, schema=adapter.schema)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer=producer)
    value = read_slot(workspace)
    terminal = {"schema_version": body["schema_version"], "record_type": "terminal",
                "producer_id": value["producer_id"], "run_id": run, "owner_digest": p.digest(body),
                "completed_at": AT, "outcome": "interrupted", "reference_complete": False,
                "execution_authorization": False}
    if producer == "source-package":
        terminal.update(archive_digest=None, provenance_digest=None, selection_digest=None,
                        sbom_association=None, association_digest=None, promotion_supported=False)
    else:
        terminal.update(artifact_sha256=None, artifact_bytes=None, upstream_and_offline_verified=False)
        if method == "pypi-venv":
            terminal["method"] = method
    with fs.absolute_dir(owned) as fd:
        atomic_record(fd, "terminal.json", terminal, schema=adapter.schema)
        with pytest.raises(p.PolicyError, match="P5_R03_ARTIFACT_TERMINAL_UNPROVEN"):
            adapter.publish_ready(fd, value)
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.inspect(workspace)["reason_codes"] == ["P5_R03_ARTIFACT_OWNER_FINALIZATION_REQUIRED"]
    assert recovery.reconcile(workspace, row["reservation_id"], finalize_incomplete=True)["status"] == "unresolved"
    assert read_slot(workspace) == value
    assert p.decode((owned / "terminal.json").read_bytes()) == terminal


@pytest.mark.parametrize("missing_ready", [False, True])
def test_phase_b_release_checksum_and_claim_replay(workspace, monkeypatch, missing_ready):
    import hashlib
    from dev_storage_release_recovery import ReleaseOwner, BASE
    monkeypatch.setattr(recovery, "wrapper_authorized", lambda value: True)
    version = "fixture-1"
    scope = [version, BOOT, 1234, TICKS]
    row = reservation.reserve(workspace, "release-dry-run", [workspace / "scratch"],
                              scope=scope, recovery=True)
    output = workspace / BASE / version
    output.mkdir(mode=0o700, parents=True)
    (output / ".dry-run-claim").mkdir(mode=0o700)
    adapter = ReleaseOwner(workspace)
    adapter.capture_owner(scope)
    recovery.bind_owner(workspace, row["reservation_id"], scope, producer="release-dry-run")
    value = read_slot(workspace)
    files = {f"pocketlab-{name}-{version}.tar.gz": b"fixture" for name in
             ("source", "runtime", "bootstrap", "pwa", "pwa-dist")}
    source_digest = hashlib.sha256(files[f"pocketlab-source-{version}.tar.gz"]).hexdigest()
    files["pocketlab-source-provenance.json"] = p.canonical(
        {"source_commit": SOURCE, "source_tree": SOURCE, "archive_sha256": source_digest})
    files["sbom-association.json"] = p.canonical({"source_sha256": source_digest})
    for name, data in files.items():
        (output / name).write_bytes(data)
    (output / "checksums.txt").write_text("".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(files.items())))
    (workspace / "dist.zip").write_bytes(b"fixture")
    (workspace / "checksums.txt").write_text(hashlib.sha256(b"fixture").hexdigest() + "  dist.zip\n")
    with adapter.open_run(workspace, value) as fd:
        adapter.capture_terminal(fd, value)
        if not missing_ready:
            adapter.publish_ready(fd, value)
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.inspect(workspace)["status"] == ("stopped_incomplete" if missing_ready else "terminal_ready")
    assert recovery.reconcile(workspace, row["reservation_id"], finalize_incomplete=missing_ready)["status"] == "completed"
    assert recovery.reconcile(workspace, row["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    (output / f"pocketlab-source-{version}.tar.gz").write_bytes(b"changed")
    assert recovery.reconcile(workspace, row["reservation_id"])["status"] == "unresolved"


def test_phase_b_docs_original_failed_cleanup_can_publish_only_marker(workspace, monkeypatch):
    import docs_scratch_lifecycle as lifecycle
    from dev_storage_docs_recovery import DocsOwner
    from dev_storage_authority import workspace_identity
    with fs.absolute_dir(workspace) as fd:
        device = p.digest({"device": fs.identity(fd)["device"]})
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": device, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    monkeypatch.setattr(lifecycle, "_process_identity", lambda pid: {
        "pid": pid, "start_identity": f"proc-start:{TICKS}", "identity_reliable": True})
    run = "b" * 32
    row = reservation.reserve(workspace, "docs", [workspace / "scratch"], scope=run, recovery=True)
    manifest = lifecycle.create_run(workspace, scratch_root=workspace / "scratch",
        source_identity={"repository": lifecycle.REPOSITORY, "repository_root": str(workspace), "head_sha": SOURCE},
        require_child_containment=True, reserved_run_id=run)
    path = Path(manifest.pop("manifest_path"))
    # Keep fixture timestamps coherent with the synthetic child receipts.
    manifest["created_at"] = AT
    overwrite(path, manifest)
    adapter = DocsOwner(workspace)
    adapter.capture_owner(run)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer="docs")
    owned = Path(manifest["persistent_evidence_path"])
    child_receipt(owned, 7)
    manifest.update(completed_at=AT, lifecycle_state="failed",
                    test_outcome={"status": "failed", "exit_code": 7, "signal": None})
    manifest["cleanup"].update(status="preserved-diagnostics", removed_owned_scratch=False, inspected_entry_count=0)
    overwrite(path, manifest)
    receipt = {"producer": manifest["producer"], "run_id": run, "schema_version": manifest["schema_version"],
               **{key: manifest[key] for key in ("created_at", "completed_at", "lifecycle_state", "test_outcome", "server_ownership")},
               "cleanup": {key: manifest["cleanup"][key] for key in ("status", "removed_owned_scratch", "inspected_entry_count")},
               "diagnostics_preserved": True}
    receipt_path = path.parent.parent / "receipts" / (run + ".json")
    receipt_path.touch(mode=0o600)
    overwrite(receipt_path, receipt)
    monkeypatch.setattr(children, "process", lambda pid: None)
    before = (path.read_bytes(), receipt_path.read_bytes())
    assert recovery.inspect(workspace)["status"] == "stopped_incomplete"
    result = recovery.reconcile(workspace, row["reservation_id"], finalize_incomplete=True)
    assert result["status"] == "completed" and result["producer_outcome"] == "failed"
    assert (path.read_bytes(), receipt_path.read_bytes()) == before
    assert Path(manifest["owned_scratch_path"]).is_dir()


def test_phase_b_controller_resumable_and_native_effects_are_not_terminals(workspace, monkeypatch):
    from dev_storage_controller_recovery import ControllerOwner, BASE, RUNS, NATIVE
    import dev_storage_controller_recovery as controller
    from dev_storage_protected import publish_root_owner
    monkeypatch.setattr(controller, "reject_tracked", lambda *a: None)
    run = "b" * 24
    row = reservation.reserve(workspace, "qualification-controller", [workspace / "scratch"], scope=run, recovery=True)
    runs = workspace / RUNS
    runs.mkdir(mode=0o700, parents=True)
    native = runs / run
    native.mkdir(mode=0o700)
    marker = publish_root_owner(native, "qualification-controller", run, SOURCE)
    adapter = ControllerOwner(workspace)
    adapter.capture(run, native, SOURCE, "b" * 40, SOURCE, marker)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer="qualification-controller")
    value = read_slot(workspace)
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.inspect(workspace)["reason_codes"] == ["P5_R03_CONTROLLER_RESUMABLE_OR_UNRESOLVED"]
    with fs.absolute_dir(workspace / BASE / run) as fd:
        atomic_record(fd, NATIVE, {"run_id": run, "reservation_id": row["reservation_id"],
                                   "execution_authorization": False})
    assert recovery.reconcile(workspace, row["reservation_id"])["reason_codes"] == ["P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED"]
    assert read_slot(workspace) == value


def test_blocked_controller_cleanup_can_retry_without_native_effects(workspace, monkeypatch):
    from dev_storage_controller_recovery import ControllerOwner, RUNS
    import dev_storage_controller_recovery as controller
    from dev_storage_protected import publish_root_owner

    monkeypatch.setattr(controller, "reject_tracked", lambda *a: None)
    run = "c" * 24
    row = reservation.reserve(workspace, "qualification-controller", [workspace / "scratch"],
                              scope=run, recovery=True)
    (workspace / RUNS).mkdir(mode=0o700, parents=True)
    native = workspace / RUNS / run
    native.mkdir(mode=0o700)
    marker = publish_root_owner(native, "qualification-controller", run, SOURCE)
    adapter = ControllerOwner(workspace)
    adapter.capture(run, native, SOURCE, "b" * 40, SOURCE, marker)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer="qualification-controller")

    manifest = {
        "schema": "pocketlab.coordinated-runtime-qualification/v2",
        "run_id": run,
        "run_root": str(native),
        "candidate_sha": SOURCE,
        "baseline_sha": "b" * 40,
        "p4_storage_owner_digest": marker,
        "p5_reservation_id": row["reservation_id"],
        "p5_r03": True,
        "production_execution": False,
        "paths": {"evidence": "evidence"},
        "phase": "cleaned",
        "next_action": "none",
        "status": "BLOCKED",
        "cleanup": {
            "status": "BLOCKED",
            "run_owned_services_stopped": False,
            "root_removed": False,
        },
    }
    overwrite(native / "qualification-run.json", manifest)

    monkeypatch.setattr(children, "process", lambda pid: None)
    with adapter.invocation({"p5_reservation_id": row["reservation_id"], "run_id": run}) as current:
        assert current["phase"] == "cleaned"
        assert current["status"] == "BLOCKED"


def test_pre_start_controller_cleanup_retries_with_explicit_unresolved_roles(workspace, monkeypatch):
    from dev_storage_component_authority import (
        CONTROLLER_RETAINED_ROLES, protected_component_inventory,
        reconcile_terminal_inventory,
    )
    from dev_storage_controller_recovery import ControllerOwner, RUNS
    import dev_storage_controller_recovery as controller
    from dev_storage_protected import publish_root_owner

    monkeypatch.setattr(controller, "reject_tracked", lambda *a: None)
    run = "d" * 24
    baseline = "b" * 40
    row = reservation.reserve(workspace, "qualification-controller", [workspace / "scratch"],
                              scope=run, recovery=True)
    (workspace / RUNS).mkdir(mode=0o700, parents=True)
    native = workspace / RUNS / run
    native.mkdir(mode=0o700)
    marker = publish_root_owner(native, "qualification-controller", run, SOURCE)
    adapter = ControllerOwner(workspace)
    adapter.capture(run, native, SOURCE, baseline, SOURCE, marker)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer="qualification-controller")

    paths = {role: role for role in CONTROLLER_RETAINED_ROLES}
    for role in ("baseline", "candidate", "evidence", "state"):
        (native / role).mkdir(mode=0o700)
    protected = protected_component_inventory(
        native, "qualification-controller", run, SOURCE, SOURCE, marker,
        paths=paths, keep_root=False, quiescent=True, baseline_commit=baseline)
    terminal_inventory = protected_component_inventory(
        native, "qualification-controller", run, SOURCE, SOURCE, marker,
        paths=paths, keep_root=False, quiescent=True, baseline_commit=baseline)
    terminal = reconcile_terminal_inventory(
        protected, root_removed=False, terminal_inventory=terminal_inventory)
    quiescence = {
        "schema_version": "pocketlab-lite.p4-run-quiescence/v1",
        "run_id": run,
        "root_identity": protected["root_identity"],
        "boot_identity": BOOT,
        "same_uid_samples": 2,
        "process_entries_examined": 0,
        "descriptor_entries_examined": 0,
        "observed_root_references": False,
        "reference_complete": False,
        "execution_authorization": False,
    }
    cleanup = {
        "status": "PASS",
        "run_owned_services_stopped": True,
        "candidate_review_services_stopped": True,
        "trust_services_stopped": True,
        "runtime_services_stopped": True,
        "assurance_key_removed": True,
        "prior_status": "BLOCKED",
        "qualification_status": "BLOCKED",
        "root_removed": False,
        "p4_quiescence": quiescence,
        "p4_protected_components": protected,
        "p4_terminal_components": terminal,
    }
    manifest = {
        "schema": "pocketlab.coordinated-runtime-qualification/v2",
        "run_id": run,
        "run_root": str(native),
        "candidate_sha": SOURCE,
        "baseline_sha": baseline,
        "p4_storage_owner_digest": marker,
        "p5_reservation_id": row["reservation_id"],
        "p5_r03": True,
        "production_execution": False,
        "paths": {"evidence": "evidence"},
        "phase": "cleaned",
        "next_action": "none",
        "status": "BLOCKED",
        "services": {"started": False, "owned": []},
        "startup": None,
        "baseline_identity": None,
        "cutover": None,
        "recovery": None,
        "cleanup": cleanup,
    }
    overwrite(native / "qualification-run.json", manifest)
    invocation = {"p5_reservation_id": row["reservation_id"], "run_id": run}

    with pytest.raises(p.PolicyError, match="P5_R03_CONTROLLER_ALREADY_FINALIZED"):
        with adapter.invocation(invocation):
            pass

    with adapter.invocation(invocation, allow_pre_start_cleanup=True) as current:
        _, fd, value = controller.CONTEXT.get()
        terminal_value, _, native_proof, outcome = adapter.cleanup_projection(fd, value)
        assert terminal_value["cleanup"]["p4_terminal_components"] == terminal
        assert native_proof == {"disposition": "not_started"}
        assert outcome == "BLOCKED"


def test_controller_run_root_creation_keeps_managed_parents_private(tmp_path, monkeypatch):
    import qualification_controller as controller

    repo = tmp_path / "repo"
    repo.mkdir(mode=0o700)
    monkeypatch.setattr(controller, "ROOT", repo)
    run = repo / ".pocketlab-dev" / "qualification-runs" / ("a" * 24)

    controller._ensure_private_run_root(run)

    for path in (repo / ".pocketlab-dev", run.parent, run):
        assert path.stat().st_uid == os.geteuid()
        assert path.stat().st_mode & 0o077 == 0


def test_phase_b_runtime_missing_terminal_never_settles(workspace, monkeypatch, tmp_path):
    import dev_storage_runtime_provenance as provenance
    from dev_storage_runtime_recovery import RuntimeOwner
    from dev_storage_protected import publish_root_owner
    monkeypatch.setattr(provenance, "reject_tracked", lambda *a: None)
    # The native scratch root must be outside the repository.
    repo = workspace / "repo"
    repo.mkdir(mode=0o700)
    native = workspace / "pocketlab-coordinated-runtime-12345678"
    native.mkdir(mode=0o700)
    with fs.absolute_dir(native) as fd:
        device = p.digest({"device": fs.identity(fd)["device"]})
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": device, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    run = "b" * 24
    row = reservation.reserve(repo, "coordinated-runtime", [native], scope=run, recovery=True)
    marker = publish_root_owner(native, "coordinated-runtime", run, SOURCE)
    provenance.publish_start(repo, native, run, SOURCE, SOURCE, marker, False)
    RuntimeOwner(repo).capture(run, native)
    recovery.bind_owner(repo, row["reservation_id"], run, producer="coordinated-runtime")
    value = read_slot(repo)
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.inspect(repo)["reason_codes"] == ["P5_R03_RUNTIME_NATIVE_OWNER_REQUIRED"]
    assert recovery.reconcile(repo, row["reservation_id"], finalize_incomplete=True)["status"] == "unresolved"
    assert read_slot(repo) == value


# Residual closure: author original interrupted terminal only from exact v2
# drain and an otherwise unfinalized browser root. No actual browser launch.
def test_residual_browser_missing_terminal_explicit_owner_finalization(workspace, monkeypatch):
    value, owned = interrupted(workspace, monkeypatch, code=0)
    (owned / owner.READY).unlink()
    (owned / "terminal.json").unlink()
    protected = owned / "reports" / "preserve.txt"
    protected.write_text("diagnostics")
    before = slot(workspace).read_bytes()
    token = value["reservation_id"]
    assert recovery.inspect(workspace)["status"] == "stopped_incomplete"
    assert not (owned / "terminal.json").exists()
    assert recovery.reconcile(workspace, token)["status"] == "unresolved"
    assert slot(workspace).read_bytes() == before
    notifications = []
    monkeypatch.setattr(admission, "notify_many", lambda root, *names: notifications.append(names))
    result = recovery.reconcile(workspace, token, finalize_incomplete=True)
    assert result["status"] == "completed" and result["producer_outcome"] == "interrupted"
    assert result["execution_authorization"] is False
    original = (owned / "terminal.json").read_bytes()
    terminal = p.decode(original)
    assert terminal["exit_code"] is None and terminal["reference_complete"] is False
    assert recovery.reconcile(workspace, token, finalize_incomplete=True)["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]
    assert (owned / "terminal.json").read_bytes() == original
    assert protected.read_text() == "diagnostics"
    assert len(notifications) == 1


@pytest.mark.parametrize("conflict", ["missing-drain", "partial", "derivative", "live"])
def test_residual_browser_missing_terminal_refuses_uncertain_history(workspace, monkeypatch, conflict):
    value, owned = interrupted(workspace, monkeypatch)
    (owned / owner.READY).unlink()
    (owned / "terminal.json").unlink()
    if conflict == "missing-drain":
        (owned / children.END).unlink()
    elif conflict == "partial":
        (owned / ".partial-fixture").write_text("preserve")
    elif conflict == "derivative":
        (workspace / ".pocketlab-dev/browser-summaries" / owned.name).mkdir(parents=True)
    else:
        monkeypatch.setattr(children, "process", lambda pid: {"start_ticks": TICKS, "zombie": False})
    before = slot(workspace).read_bytes()
    assert recovery.reconcile(workspace, value["reservation_id"], finalize_incomplete=True)["status"] == "unresolved"
    assert slot(workspace).read_bytes() == before
    assert not (owned / "terminal.json").exists()
    assert not (owned / owner.READY).exists()
    if conflict == "partial":
        assert (owned / ".partial-fixture").read_text() == "preserve"


def test_residual_controller_context_cannot_substitute_run(workspace):
    from dev_storage_controller_recovery import CONTEXT, RUNS, require_invocation
    run_id = "b" * 24
    binding = {"reservation_id": "c" * 32, "recovery": {"run_id": run_id}, "source_head": SOURCE}
    run = {"p5_r03": True, "p5_reservation_id": binding["reservation_id"],
           "run_id": run_id, "candidate_sha": SOURCE, "run_root": str(workspace / RUNS / run_id)}
    token = CONTEXT.set((workspace, -1, binding))
    try:
        require_invocation(run)
        for field, wrong in (("run_id", "e" * 24), ("candidate_sha", "e" * 40),
                             ("run_root", str(workspace / "other"))):
            with pytest.raises(p.PolicyError, match="P5_R03_CONTROLLER_INVOCATION_REQUIRED"):
                require_invocation({**run, field: wrong})
    finally:
        CONTEXT.reset(token)


@pytest.fixture
def residual_native_committed():
    grant = "d" * 32
    digest = "e" * 64
    journal = {"schema": "pocketlab.backend-promotion-journal/v1", "sanitized": True,
               "mode": "live_isolated_qualification", "grant_id": grant,
               "candidate_sha": SOURCE, "current_production_sha": "b" * 40,
               "sequence": 8, "handoff_sha256": digest, "authorization_digest": digest,
               "recovery_authorization_digest": digest, "phase": "committed",
               "status": "committed", "runtime_convergence": "confirmed",
               "qualification_execution": True, "production_execution": False,
               "claim_observed": True, "health": {"healthy": True, "consecutive_observations": 3}}
    manifest = {"candidate_sha": SOURCE, "baseline_sha": "b" * 40, "status": "PASS",
                "cutover": {"status": "PASS", "owner": {"status": "committed",
                    "generation": {"source_commit": SOURCE, "handoff_sha256": digest,
                                   "runtime_convergence": "confirmed"}}}}
    return journal, manifest, {"grant_id": grant}


def test_residual_native_journal_terminal_preserves_controller_outcome(residual_native_committed):
    from dev_storage_controller_recovery import journal_disposition
    journal, manifest, intent = residual_native_committed
    assert journal_disposition(journal, manifest, intent) == "candidate_committed"
    manifest.update(status="BLOCKED", recovery={"status": "NOT_RUN", "reason_code": "already_terminal",
                    "owner": {"status": "already_terminal", "disposition": "candidate_committed"}})
    assert journal_disposition(journal, manifest, intent) == "candidate_committed"
    assert manifest["status"] == "BLOCKED"


@pytest.mark.parametrize("field,replacement", [
    ("phase", "manual_recovery_required"), ("status", "blocked"),
    ("grant_id", "f" * 32), ("candidate_sha", "f" * 40),
    ("runtime_convergence", "uncertain"), ("production_execution", True),
    ("health", {"healthy": True, "consecutive_observations": 1}),
])
def test_residual_native_journal_refuses_conflicting_terminal(residual_native_committed, field, replacement):
    from dev_storage_controller_recovery import journal_disposition
    journal, manifest, intent = residual_native_committed
    journal[field] = replacement
    with pytest.raises(p.PolicyError, match="P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED"):
        journal_disposition(journal, manifest, intent)


def test_residual_native_recovery_requires_original_owner_and_finalized_claim(residual_native_committed):
    from dev_storage_controller_recovery import journal_disposition
    journal, manifest, intent = residual_native_committed
    journal.update(phase="rolled_back", status="rolled_back",
                   recovery_disposition="recovery_completed_and_verified",
                   grant_finalization={"status": "failed_grant_finalized", "grant_id_present": True,
                                       "finalization": "failed", "sanitized": True})
    manifest["recovery"] = {"status": "PASS", "owner": {"status": "rolled_back",
        "disposition": "recovery_completed_and_verified"}, "newer_writes": {"state": "not_executed"}}
    assert journal_disposition(journal, manifest, intent) == "recovery_completed_and_verified"
    manifest["recovery"]["newer_writes"]["state"] = "blocked"
    with pytest.raises(p.PolicyError, match="P5_R03_CONTROLLER_NATIVE_OWNER_REQUIRED"):
        journal_disposition(journal, manifest, intent)


@pytest.mark.parametrize("conflict", [None, "source", "recreated", "finalizer", "absent-publication"])
def test_residual_controller_removed_root_exact_projection(workspace, monkeypatch, conflict):
    import dev_storage_controller_recovery as controller
    from dev_storage_component_authority import CONTROLLER_RETAINED_ROLES, protected_component_inventory, reconcile_terminal_inventory
    from dev_storage_protected import publish_root_owner
    monkeypatch.setattr(controller, "reject_tracked", lambda *a: None)
    # Exercise real P4 component publication and dependency readback, not
    # a substituted success result. Native shutdown remains fixture-only.
    monkeypatch.setattr(p, "ROOT", workspace)
    from dev_storage_component_authority import publish_controller
    run = "b" * 24
    row = reservation.reserve(workspace, "qualification-controller", [workspace / "scratch"], scope=run, recovery=True)
    runs = workspace / controller.RUNS
    runs.mkdir(mode=0o700, parents=True)
    native = runs / run
    native.mkdir(mode=0o700)
    marker = publish_root_owner(native, "qualification-controller", run, SOURCE)
    adapter = controller.ControllerOwner(workspace)
    adapter.capture(run, native, SOURCE, "b" * 40, SOURCE, marker)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer="qualification-controller")
    value = read_slot(workspace)
    paths = {role: role for role in CONTROLLER_RETAINED_ROLES}
    for role in paths.values():
        (native / role).mkdir(mode=0o700)
    with fs.absolute_dir(native) as native_fd:
        root_digest = p.digest(fs.identity(native_fd))
    cleanup = {"status": "PASS", "run_owned_services_stopped": True,
               "candidate_review_services_stopped": True, "trust_services_stopped": True,
               "runtime_services_stopped": True, "assurance_key_removed": True,
               "prior_status": "BLOCKED", "qualification_status": "BLOCKED", "root_removed": False,
               "p4_quiescence": {"schema_version": "pocketlab-lite.p4-run-quiescence/v1",
                   "run_id": run, "root_identity": root_digest, "boot_identity": BOOT,
                   "same_uid_samples": 2, "process_entries_examined": 0,
                   "descriptor_entries_examined": 0, "observed_root_references": False,
                   "reference_complete": False, "execution_authorization": False},
               "p4_protected_components": protected_component_inventory(
                   native, "qualification-controller", run, SOURCE, SOURCE, marker,
                   paths=paths, keep_root=False, quiescent=True, baseline_commit="b" * 40)}
    manifest = {"schema": "pocketlab.coordinated-runtime-qualification/v2",
                "run_id": run, "run_root": str(native), "candidate_sha": SOURCE,
                "baseline_sha": "b" * 40, "p4_storage_owner_digest": marker,
                "p5_reservation_id": row["reservation_id"], "p5_r03": True,
                "production_execution": False, "paths": {"evidence": "evidence"},
                "phase": "cleaned", "next_action": "none", "status": "BLOCKED",
                "cleanup": cleanup}
    with fs.absolute_dir(native) as native_fd:
        atomic_record(native_fd, "qualification-run.json", manifest)
    with adapter.open_run(workspace, value) as fd:
        token = controller.CONTEXT.set((workspace, fd, value))
        try:
            adapter.capture_removal(fd, value, manifest)
        finally:
            controller.CONTEXT.reset(token)
    shutil.rmtree(native)  # disposable fixture, not a real producer root
    cleanup = {**cleanup, "root_removed": True}
    cleanup["p4_terminal_components"] = reconcile_terminal_inventory(
        cleanup["p4_protected_components"], root_removed=True, root_absence_observed=True)
    if conflict == "absent-publication":
        with adapter.open_run(workspace, value) as fd:
            token = controller.CONTEXT.set((workspace, fd, value))
            try:
                adapter.capture_terminal(fd, value, {**manifest, "cleanup": cleanup})
            finally:
                controller.CONTEXT.reset(token)
    else:
        publish_controller(workspace, {**manifest, "cleanup": cleanup})
    source_path = workspace / controller.SOURCES / (run + ".json")
    if conflict == "source":
        source = p.decode(source_path.read_bytes())
        overwrite(source_path, {**source, "cleanup_digest": "f" * 64})
    monkeypatch.setattr(children, "process", lambda pid: None)
    if conflict == "recreated":
        native.mkdir(mode=0o700)
    if conflict == "finalizer":
        # Different process identity must never authorize settlement.
        monkeypatch.setattr(children, "process", lambda pid: {"pid": pid, "start_ticks": TICKS + 1, "zombie": False})
    result = recovery.reconcile(workspace, row["reservation_id"], finalize_incomplete=True)
    if conflict and conflict != "absent-publication":
        assert result["status"] == "unresolved"
        assert read_slot(workspace) == value
    else:
        assert result["status"] == "completed"
        assert result["producer_outcome"] == "BLOCKED"
        assert not native.exists()
        assert recovery.reconcile(workspace, row["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]


@pytest.mark.parametrize("code", [0, 7])
@pytest.mark.parametrize("window", ["receipt", "manifest"])
def test_producer_closure_docs_original_checkpoint_replays_publication(workspace, monkeypatch, code, window):
    import docs_scratch_lifecycle as lifecycle
    from dev_storage_docs_recovery import DocsOwner, OWNER_TERMINAL
    with fs.absolute_dir(workspace) as fd:
        device = p.digest({"device": fs.identity(fd)["device"]})
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": device, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    source = {"repository": lifecycle.REPOSITORY, "repository_root": str(workspace), "head_sha": SOURCE}
    monkeypatch.setattr(lifecycle, "_git_identity", lambda root: source)
    monkeypatch.setattr(lifecycle, "utc_now", lambda: AT)
    monkeypatch.setattr(lifecycle, "_process_identity", lambda pid: {
        "pid": pid, "start_identity": f"proc-start:{TICKS}", "identity_reliable": True})
    monkeypatch.setattr(lifecycle, "_tracked_paths_under", lambda *a: False)
    run = "d" * 32
    row = reservation.reserve(workspace, "docs", [workspace / "scratch"], scope=run, recovery=True)
    manifest = lifecycle.create_run(workspace, scratch_root=workspace / "scratch",
        source_identity=source, require_child_containment=True, reserved_run_id=run)
    path = Path(manifest.pop("manifest_path"))
    adapter = DocsOwner(workspace)
    adapter.capture_owner(run)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer="docs")
    owned = Path(manifest["persistent_evidence_path"])
    child_receipt(owned, code)
    protected = owned / "reports" / "preserve.txt"
    protected.write_text("fixture diagnostic")
    receipt_path = path.parent.parent / "receipts" / (run + ".json")
    original_write = lifecycle._atomic_json
    def interrupt(target, *args, **kwargs):
        if target == (receipt_path if window == "receipt" else path):
            raise OSError("fixture interruption after original cleanup checkpoint")
        return original_write(target, *args, **kwargs)
    with monkeypatch.context() as m:
        m.setattr(lifecycle, "_atomic_json", interrupt)
        with pytest.raises(OSError, match="fixture interruption"):
            lifecycle.finalize_run(path, outcome="success" if code == 0 else "failed", exit_code=code)
    assert (owned / OWNER_TERMINAL).is_file()
    assert (receipt_path.is_file()) == (window == "manifest")
    assert Path(manifest["owned_scratch_path"]).exists() == (code != 0)
    monkeypatch.setattr(children, "process", lambda pid: None)
    before = slot(workspace).read_bytes()
    assert recovery.inspect(workspace)["status"] == "stopped_incomplete"
    assert slot(workspace).read_bytes() == before
    assert recovery.reconcile(workspace, row["reservation_id"])["status"] == "unresolved"
    result = recovery.reconcile(workspace, row["reservation_id"], finalize_incomplete=True)
    assert result["status"] == "completed" and result["producer_outcome"] == ("success" if code == 0 else "failed")
    assert protected.read_text() == "fixture diagnostic"
    assert recovery.reconcile(workspace, row["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]


@pytest.mark.parametrize("removed", [False, True])
@pytest.mark.parametrize("window", ["ready", "terminal", "component"])
@pytest.mark.parametrize("external_evidence", [False, True])
def test_producer_closure_runtime_original_terminal_and_real_component(
        workspace, monkeypatch, removed, window, external_evidence):
    import dev_storage_runtime_provenance as provenance
    from dev_storage_runtime_recovery import RuntimeOwner
    from dev_storage_component_authority import RUNTIME_RETAINED_ROLES, protected_component_inventory, reconcile_terminal_inventory
    from dev_storage_protected import publish_root_owner
    repo = workspace / "repo"
    repo.mkdir(mode=0o700)
    monkeypatch.setattr(p, "ROOT", repo)
    native = workspace / "pocketlab-coordinated-runtime-12345678"
    native.mkdir(mode=0o700)
    with fs.absolute_dir(native) as fd:
        device = p.digest({"device": fs.identity(fd)["device"]})
    monkeypatch.setattr(reservation, "observations", lambda *a: ("linux", [
        {"filesystem_identity": device, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    run = "e" * 24
    row = reservation.reserve(repo, "coordinated-runtime", [native], scope=run, recovery=True)
    marker = publish_root_owner(native, "coordinated-runtime", run, SOURCE, keep_root=not removed)
    owner_digest = provenance.publish_start(repo, native, run, SOURCE, SOURCE, marker, not removed)
    adapter = RuntimeOwner(repo)
    evidence_dir = workspace / "external-r03-evidence" if external_evidence else None
    if evidence_dir is not None:
        evidence_dir.mkdir(mode=0o700)
    adapter.capture(run, native, evidence_dir=evidence_dir)
    recovery.bind_owner(repo, row["reservation_id"], run, producer="coordinated-runtime")
    paths = {role: role for role in RUNTIME_RETAINED_ROLES}
    for role in paths.values():
        (native / role).mkdir(mode=0o700)
    inventory = protected_component_inventory(native, "coordinated-runtime", run, SOURCE, SOURCE,
        marker, paths=paths, keep_root=not removed, quiescent=True)
    quiescence = {"schema_version": "pocketlab-lite.p4-run-quiescence/v1",
                  "run_id": run, "root_identity": inventory["root_identity"], "boot_identity": BOOT,
                  "same_uid_samples": 2, "process_entries_examined": 0, "descriptor_entries_examined": 0,
                  "observed_root_references": False, "reference_complete": False, "execution_authorization": False}
    # Disposable fixture root only. Native service shutdown and live proc
    # scan are separate host qualification cases, not inferred from this fixture.
    if removed:
        shutil.rmtree(native)
    terminal_components = reconcile_terminal_inventory(inventory, root_removed=removed,
        root_absence_observed=removed, terminal_inventory=None if removed else inventory)
    report = {"run_id": run, "candidate_sha": SOURCE, "status": "BLOCKED",
              "p4_storage_owner_digest": marker, "p4_run_owner_digest": owner_digest,
              "p4_keep_root": not removed, "cleanup": {"status": "PASS",
                  "run_owned_services_stopped": True, "root_removed": removed},
              "p4_terminal_components": terminal_components, "p4_quiescence": quiescence,
              "cutover": {"status": "NOT_RUN", "attempted": False, "production_execution": False}}
    report_dir = evidence_dir or (repo / ".pocketlab-dev/validation" / ("coordinated-runtime-" + SOURCE))
    report_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    overwrite(report_dir / "coordinated-runtime-preflight.json", report)
    value = read_slot(repo)
    with monkeypatch.context() as m:
        if window == "terminal":
            original = provenance.atomic_record
            def interrupt(fd, name, body, **kw):
                if name == "terminal.json":
                    raise OSError("fixture terminal interruption")
                return original(fd, name, body, **kw)
            m.setattr(provenance, "atomic_record", interrupt)
            with pytest.raises(OSError, match="fixture terminal interruption"):
                provenance.publish_terminal(repo, run, owner_digest, report, root_removed=removed, binding=value)
        else:
            if window == "component":
                def unavailable(*a, **kw):
                    raise OSError("fixture component interruption")
                m.setattr("dev_storage_component_authority.publish", unavailable)
            provenance.publish_terminal(repo, run, owner_digest, report, root_removed=removed, binding=value)
    monkeypatch.setattr("dev_storage_run_quiescence.guarded", lambda *a: quiescence)
    monkeypatch.setattr(children, "process", lambda pid: None)
    assert recovery.inspect(repo)["status"] == "stopped_incomplete"
    result = recovery.reconcile(repo, row["reservation_id"], finalize_incomplete=True)
    assert result["status"] == "completed" and result["producer_outcome"] == "BLOCKED"
    assert native.exists() == (not removed)
    assert recovery.reconcile(repo, row["reservation_id"])["reason_codes"] == ["P5_R03_ALREADY_SETTLED"]


def test_runtime_external_evidence_path_fails_closed_before_claim(workspace):
    from dev_storage_runtime_recovery import prepare_evidence_dir

    repo = workspace / "repo"
    repo.mkdir(mode=0o700)
    public = workspace / "public-evidence"
    public.mkdir(mode=0o755)
    with pytest.raises(p.PolicyError, match="P5_R03_EVIDENCE_PATH_UNOWNED"):
        prepare_evidence_dir(repo, SOURCE, public)
    with pytest.raises(p.PolicyError, match="P5_R03_EVIDENCE_PATH_UNSUPPORTED"):
        prepare_evidence_dir(repo, SOURCE, repo / "other-evidence")
    alias = workspace / "evidence-alias"
    target = workspace / "private-evidence"
    target.mkdir(mode=0o700)
    alias.symlink_to(target, target_is_directory=True)
    with pytest.raises(p.PolicyError, match="P5_R03_EVIDENCE_PATH_CUSTODY_INVALID"):
        prepare_evidence_dir(repo, SOURCE, alias)
