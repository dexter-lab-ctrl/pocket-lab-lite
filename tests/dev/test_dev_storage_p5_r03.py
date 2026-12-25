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


def test_normal_browser_settlement_uses_same_owner_boundary(workspace):
    with browser.managed_run(workspace) as (owned, result):
        result.update(exit_code=0, child_terminal_digest=child_receipt(owned, 0))
    assert read_slot(workspace)["state"] == "completed"
    assert (owned / owner.READY).is_file()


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
               ROOT / "scripts/dev/lite/dev_storage_runtime_recovery.py",
               ROOT / "scripts/dev/lite/dev_storage_controller_recovery.py")
    discovered = set()
    for path in sources:
        discovered.update(re.findall(r'"(P5_R03_[A-Z0-9_]+)"', path.read_text()))
    assert known == discovered
