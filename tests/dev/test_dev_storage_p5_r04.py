"""P5 R04 shared admission, enrollment and crash-boundary contracts."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_policy as p
import dev_storage_browser as browser
import dev_storage_child_session as children
import dev_storage_fs as fs
import dev_storage_p5_recovery as recovery
import dev_storage_r04_coordination as r04
import dev_storage_reservation as reservation
from dev_storage_receipts import atomic_record


SOURCE = "a" * 40
AT = "2026-12-26T08:00:00Z"


@pytest.fixture
def workspaces(tmp_path, monkeypatch):
    a = tmp_path / "workspace-a"
    b = tmp_path / "workspace-b"
    a.mkdir(mode=0o700)
    b.mkdir(mode=0o700)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    monkeypatch.delenv("POCKETLAB_P4_STANDARD_RESERVATION", raising=False)
    monkeypatch.delenv("POCKETLAB_P4_REAL_CASE", raising=False)
    monkeypatch.setattr(reservation, "LocalObservation", lambda *_args: None)
    monkeypatch.setattr(reservation, "reject_tracked", lambda *_args: None)
    monkeypatch.setattr(reservation, "fence_p3", lambda *_args: None)
    monkeypatch.setattr(reservation, "git", lambda *_args: SOURCE)
    monkeypatch.setattr(reservation, "now_utc", lambda: AT)
    monkeypatch.setattr(browser, "_git_identity", lambda *_args: {"head_sha": SOURCE})
    monkeypatch.setattr(browser, "now_utc", lambda: AT)
    monkeypatch.setattr(children, "boot_identity", lambda: "d" * 64)
    monkeypatch.setattr(children, "process", lambda pid: {"pid": pid, "start_ticks": 12345, "zombie": False})
    monkeypatch.setattr(browser, "_process_identity", lambda _pid: {"start_identity": "proc-start:12345"})
    monkeypatch.setattr(reservation, "observations", lambda *_args: ("linux", [
        {"filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    r04.enroll(a)
    r04.enroll(b)
    return a, b


def _slot_bytes():
    return (r04._state_path() / r04.DOMAIN_SLOT).read_bytes()


def _reserve(root, producer="docs", scope="run-0001"):
    return reservation.reserve(root, producer, [root / "scratch"], scope=scope)


def _complete(root, row, scope):
    reservation.complete(root, "docs", row["reservation_id"],
                         {"run_id": scope, "outcome": "success"}, scope=scope)


def _child_receipt(owned, code):
    start = {"schema_version": children.VERSION, "record_type": "start",
             "run_id": owned.name, "pid": 1234, "start_ticks": 123,
             "boot": "d" * 64, "at": AT}
    end = {"schema_version": children.VERSION, "record_type": "terminal",
           "run_id": owned.name, "start_digest": p.digest(start), "at": AT,
           "exit_code": code, "state": "contained_quiescent", "remaining": 0,
           "reference_complete": False}
    with fs.absolute_dir(owned) as fd:
        atomic_record(fd, children.START, start, schema="p4-child-session")
        atomic_record(fd, children.END, end, schema="p4-child-session")
    return p.digest(end)


def test_enrollment_binds_common_domain_and_distinct_workspaces(workspaces):
    a, b = workspaces
    left = r04.validate_enrollment(a)
    right = r04.validate_enrollment(b)
    assert left["domain_id"] == right["domain_id"]
    assert left["workspace"] != right["workspace"]
    assert left["state_path_digest"] == right["state_path_digest"]
    assert r04.status(a)["state"] == "none"
    assert r04.status(b)["state"] == "none"


def test_enrollment_retry_reuses_durable_member_after_local_marker_gap(workspaces):
    a, _ = workspaces
    first = r04.validate_enrollment(a)
    (a / r04.LOCAL_DOMAIN / r04.LOCAL_SLOT).unlink()
    retried = r04.enroll(a)
    assert retried == first
    assert r04.validate_enrollment(a) == first


@pytest.mark.parametrize("producer", sorted(reservation.CANONICAL_PRODUCERS))
def test_registered_managed_producers_use_shared_admission_seam(workspaces, producer):
    a, _ = workspaces
    scope = f"route-{producer}"
    row = reservation.reserve(a, producer, [a / "scratch"], scope=scope)
    assert row["producer_id"] == reservation.CANONICAL_PRODUCERS[producer]
    assert row["r04_transaction_id"]
    reservation.complete(a, producer, row["reservation_id"],
                         {"run_id": scope, "outcome": "success"}, scope=scope)
    assert r04.status(a)["state"] == "completed"


def test_shared_slot_excludes_second_workspace_and_releases_after_exact_completion(workspaces):
    a, b = workspaces
    first = _reserve(a, scope="run-a")
    status_before = r04.status(b)
    assert status_before["state"] == "local_published"
    assert status_before["transaction_id"] == first["r04_transaction_id"]
    with pytest.raises(p.PolicyError, match="P5_R04_SHARED_SLOT_BUSY"):
        _reserve(b, scope="run-b")
    assert not (b / reservation.DOMAIN / reservation.SLOT).exists()
    _complete(a, first, "run-a")
    assert r04.status(b)["state"] == "completed"
    second = _reserve(b, scope="run-b")
    assert second["r04_transaction_id"] != first["r04_transaction_id"]
    _complete(b, second, "run-b")
    assert r04.status(a)["state"] == "completed"


def test_prepared_shared_publication_survives_process_exit_and_blocks_admission(workspaces):
    a, b = workspaces
    marker = r04.validate_enrollment(a)
    prepared = r04.prepare(
        a,
        producer="docs",
        scope=p.digest("prepared-run"),
        local_reservation_id="1" * 32,
        source_head=SOURCE,
        source_tree=SOURCE,
        policy_digest="2" * 64,
        filesystems=["3" * 64],
    )
    before = _slot_bytes()
    assert r04.status(a)["state"] == "prepared"
    assert r04.status(a)["execution_authorization"] is False
    assert _slot_bytes() == before
    with pytest.raises(p.PolicyError, match="P5_R04_SHARED_SLOT_BUSY"):
        _reserve(b, scope="run-b")
    assert r04.validate_enrollment(a)["domain_id"] == marker["domain_id"]
    assert prepared["local_reservation_id"] == "1" * 32


def test_settlement_pending_is_recoverable_and_idempotent(workspaces, monkeypatch):
    a, _ = workspaces
    first = _reserve(a, scope="run-a")
    original = r04._finish_settlement

    def interrupt(*_args, **_kwargs):
        raise OSError("fixture interruption after shared settlement pending")

    monkeypatch.setattr(r04, "_finish_settlement", interrupt)
    with pytest.raises(OSError, match="settlement pending"):
        _complete(a, first, "run-a")
    assert r04.status(a)["state"] == "settlement_pending"
    monkeypatch.setattr(r04, "_finish_settlement", original)
    settled = r04.reconcile(a, first["r04_transaction_id"])
    assert settled["state"] == "completed"
    assert r04.reconcile(a, first["r04_transaction_id"])["state"] == "completed"


def test_enrolled_browser_route_uses_r03_terminal_and_shared_replay(workspaces):
    a, b = workspaces
    with browser.managed_run(a) as (owned, result):
        result.update(exit_code=0, child_terminal_digest=_child_receipt(owned, 0))
    local = p.decode((a / reservation.DOMAIN / reservation.SLOT).read_bytes())
    assert local["state"] == "completed"
    assert local["recovery"]["owner_digest"] is not None
    shared = r04.status(b)
    assert shared["state"] == "completed"
    replay = r04.reconcile(a, shared["transaction_id"])
    assert replay["state"] == "completed"
    with browser.managed_run(b) as (owned, result):
        result.update(exit_code=0, child_terminal_digest=_child_receipt(owned, 0))
    assert r04.status(a)["state"] == "completed"


def test_enrollment_refuses_preexisting_active_local_reservation(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir(mode=0o700)
    state = tmp_path / "state"
    monkeypatch.setenv("XDG_STATE_HOME", str(state))
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    monkeypatch.setattr(reservation, "LocalObservation", lambda *_args: None)
    monkeypatch.setattr(reservation, "reject_tracked", lambda *_args: None)
    monkeypatch.setattr(reservation, "fence_p3", lambda *_args: None)
    monkeypatch.setattr(reservation, "git", lambda *_args: SOURCE)
    monkeypatch.setattr(reservation, "now_utc", lambda: AT)
    monkeypatch.setattr(reservation, "observations", lambda *_args: ("linux", [
        {"filesystem_identity": "c" * 64, "free_bytes": 200 * 1024**3,
         "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))
    local = _reserve(root, scope="legacy-run")
    with pytest.raises(p.PolicyError, match="P5_R04_LOCAL_RESERVATION_UNRESOLVED"):
        r04.enroll(root)
    assert not (root / r04.LOCAL_DOMAIN / r04.LOCAL_SLOT).exists()
    assert reservation.status(root)["reservation_id"] == local["reservation_id"]


def test_changed_state_location_and_alias_fail_closed(workspaces, monkeypatch, tmp_path):
    a, _ = workspaces
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "other-state"))
    changed = r04.status(a)
    assert changed["status"] == "blocked"
    assert changed["reason_codes"] == ["P5_R04_COORDINATOR_IDENTITY_CHANGED"]

    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state-alias"))
    (tmp_path / "state-alias").symlink_to(tmp_path / "state", target_is_directory=True)
    aliased = r04.status(a)
    assert aliased["status"] == "blocked"
    assert aliased["reason_codes"] == ["P5_R04_COORDINATOR_PATH_ALIAS"]


def test_read_only_status_does_not_create_state(tmp_path, monkeypatch):
    root = tmp_path / "workspace"
    root.mkdir(mode=0o700)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    before = set(tmp_path.iterdir())
    result = r04.status(root)
    assert result["status"] == "unenrolled"
    assert set(tmp_path.iterdir()) == before
    assert not (root / ".pocketlab-dev").exists()


def test_lifecycle_claim_is_shared_and_normal_completion_is_reusable(workspaces, monkeypatch):
    a, b = workspaces
    monkeypatch.setattr("dev_storage_qualification_preflight.git", lambda *_args: SOURCE)
    with r04.lifecycle(a):
        assert r04.status(b)["state"] == "executing"
        with pytest.raises(p.PolicyError, match="P5_R04_SHARED_SLOT_BUSY"):
            r04.begin_lifecycle(b)
    assert r04.status(b)["state"] == "completed"
    with r04.lifecycle(b):
        assert r04.status(a)["state"] == "executing"


def test_malformed_shared_slot_is_uncertain_and_never_overwritten(workspaces):
    a, b = workspaces
    first = _reserve(a, scope="run-a")
    slot = r04._state_path() / r04.DOMAIN_SLOT
    slot.write_text("{}\n", encoding="ascii")
    result = r04.status(b)
    assert result["status"] == "blocked"
    assert result["reason_codes"] == ["SCHEMA_INVALID_P5_R04_COORDINATION"]
    with pytest.raises(p.PolicyError, match="SCHEMA_INVALID_P5_R04_COORDINATION"):
        _reserve(b, scope="run-b")
    assert slot.read_text(encoding="ascii") == "{}\n"
    assert first["r04_transaction_id"]


def test_r04_contracts_and_local_link_are_schema_valid(workspaces):
    a, _ = workspaces
    row = _reserve(a, scope="run-a")
    local = p.decode((a / reservation.DOMAIN / reservation.SLOT).read_bytes())
    shared = p.decode((r04._state_path() / r04.DOMAIN_SLOT).read_bytes())
    p.validate_schema("p5-producer-reservation", local)
    p.validate_schema("p5-r04-coordination", shared)
    assert local["coordination"]["transaction_id"] == shared["transaction_id"]
    assert row["r04_domain_id"] == shared["domain_id"]
