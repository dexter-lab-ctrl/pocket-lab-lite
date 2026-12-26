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


def test_lifecycle_claim_requires_authoritative_p3_receipt(workspaces, monkeypatch):
    a, b = workspaces
    monkeypatch.setattr("dev_storage_qualification_preflight.git", lambda *_args: SOURCE)
    operation = "e" * 64
    terminal = {"operation_id": operation, "outcome": "completed",
                "verification": "verified", "recovery_required": False,
                "receipt": "authoritative-p3"}
    monkeypatch.setattr(r04, "_authoritative_p3_receipt", lambda *_args: terminal)
    with r04.lifecycle(a, operation_id=operation):
        assert r04.status(b)["state"] == "executing"
        with pytest.raises(p.PolicyError, match="P5_R04_SHARED_SLOT_BUSY"):
            r04.begin_lifecycle(b)
    assert r04.status(b)["state"] == "completed"
    shared = p.decode((r04._state_path() / r04.DOMAIN_SLOT).read_bytes())
    assert shared["terminal_digest"] == p.digest(terminal)
    with r04.lifecycle(b, operation_id="f" * 64):
        assert r04.status(a)["state"] == "executing"


def test_interrupted_p3_lifecycle_reconciles_only_from_exact_receipt(workspaces, monkeypatch):
    a, _ = workspaces
    monkeypatch.setattr("dev_storage_qualification_preflight.git", lambda *_args: SOURCE)
    operation = "a" * 64
    monkeypatch.setattr(r04, "_authoritative_p3_receipt",
                        lambda *_args: (_ for _ in ()).throw(
                            p.PolicyError("P5_R04_P3_TERMINAL_UNPROVEN")))
    with r04.lifecycle(a, operation_id=operation) as claim:
        transaction = claim["transaction_id"]
    assert r04.status(a)["state"] == "interrupted"
    terminal = {"operation_id": operation, "outcome": "completed",
                "verification": "verified", "recovery_required": False,
                "receipt": "authoritative-recovery"}
    monkeypatch.setattr(r04, "_authoritative_p3_receipt", lambda *_args: terminal)
    settled = r04.reconcile_lifecycle(a, transaction)
    assert settled["state"] == "completed"
    assert settled["terminal_digest"] == p.digest(terminal)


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


def _history_base(root):
    return r04.prepare(root, producer="docs", scope=p.digest("history-base"),
                       local_reservation_id="1" * 32, source_head=SOURCE,
                       source_tree=SOURCE, policy_digest="2" * 64,
                       filesystems=["3" * 64])


def _fill_history(base, count=128, protected_index=None):
    rows = []
    for index in range(count):
        transaction_id = f"{index:032x}"
        row = {**base, "transaction_id": transaction_id, "state": "completed",
               "updated_at": AT, "local_binding_digest": "4" * 64,
               "terminal_digest": "5" * 64,
               "r03_binding_digest": "6" * 64 if index == protected_index else None}
        rows.append(row)
    with fs.absolute_dir(r04._state_path()) as state:
        with fs.relative_dir(state, r04.HISTORY, private=True) as history:
            for row in rows:
                atomic_record(history, row["transaction_id"] + ".json", row,
                              schema="p5-r04-coordination")
    return rows


def test_completed_history_rolls_over_with_explicit_outside_window_replay(workspaces):
    a, _ = workspaces
    base = _history_base(a)
    rows = _fill_history(base, protected_index=0)
    old = {**base, "transaction_id": "f" * 32, "state": "completed",
           "updated_at": AT, "local_binding_digest": "7" * 64,
           "terminal_digest": "8" * 64, "r03_binding_digest": None}
    with fs.absolute_dir(r04._state_path()) as state:
        r04._archive_completed(state, old)
    history = r04._state_path() / r04.HISTORY
    names = [item.name for item in history.iterdir()
             if item.name.endswith(".json") and item.name != r04.HISTORY_COMPACTION]
    assert len(names) == r04.MAX_HISTORY
    # A completed R03 binding with an exact terminal/local binding is redundant
    # coordinator metadata and may leave the bounded replay window.
    assert not (history / (rows[0]["transaction_id"] + ".json")).exists()
    assert (history / r04.HISTORY_COMPACTION).exists()
    with pytest.raises(p.PolicyError, match="P5_R04_TRANSACTION_OUTSIDE_REPLAY_WINDOW"):
        r04.reconcile(a, rows[0]["transaction_id"])


def test_history_rollover_interruption_is_durable_and_resumable(workspaces, monkeypatch):
    a, _ = workspaces
    base = _history_base(a)
    _fill_history(base)
    old = {**base, "transaction_id": "f" * 32, "state": "completed",
           "updated_at": AT, "local_binding_digest": "7" * 64,
           "terminal_digest": "8" * 64, "r03_binding_digest": None}
    original_unlink = r04.os.unlink
    interrupted = {"value": False}

    def stop_once(name, *args, **kwargs):
        if kwargs.get("dir_fd") is not None and not interrupted["value"]:
            interrupted["value"] = True
            raise OSError("fixture rollover interruption")
        return original_unlink(name, *args, **kwargs)

    monkeypatch.setattr(r04.os, "unlink", stop_once)
    with fs.absolute_dir(r04._state_path()) as state:
        with pytest.raises(OSError, match="rollover interruption"):
            r04._archive_completed(state, old)
    assert r04.status(a)["reason_codes"] == ["P5_R04_HISTORY_ROLLOVER_UNCERTAIN"]
    monkeypatch.setattr(r04.os, "unlink", original_unlink)
    with fs.absolute_dir(r04._state_path()) as state:
        assert r04._resume_history_rollover(state) is True
    assert r04.status(a)["status"] == "ready"


def test_public_repeated_rollover_generations_retire_completed_intents(workspaces, monkeypatch):
    a, _ = workspaces
    monkeypatch.setattr(r04, "MAX_HISTORY", 4)
    for index in range(12):
        scope = f"public-rollover-{index:02d}"
        row = _reserve(a, scope=scope)
        _complete(a, row, scope)
    history = r04._state_path() / r04.HISTORY
    compaction = p.decode((history / r04.HISTORY_COMPACTION).read_bytes())
    records = [item for item in history.iterdir()
               if item.name.endswith(".json") and item.name != r04.HISTORY_COMPACTION]
    intents = list((a / r04.LOCAL_DOMAIN).glob(r04.LOCAL_INTENT_PREFIX + "*" + r04.LOCAL_INTENT_SUFFIX))
    assert compaction["generation"] >= 7
    assert len(records) == r04.MAX_HISTORY
    assert intents == []
    assert r04.reconcile(a, p.decode((r04._state_path() / r04.DOMAIN_SLOT).read_bytes())["transaction_id"])["state"] == "completed"


def test_public_sustained_r03_and_p3_transactions_cross_retention_bound(workspaces, monkeypatch):
    a, _ = workspaces
    monkeypatch.setattr("dev_storage_qualification_preflight.git", lambda *_args: SOURCE)
    monkeypatch.setattr(
        r04,
        "_authoritative_p3_receipt",
        lambda _root, value: {
            "operation_id": value["p3_operation_id"],
            "outcome": "completed",
            "verification": "verified",
            "recovery_required": False,
            "receipt": "public-p3",
        },
    )
    with browser.managed_run(a) as (owned, result):
        result.update(exit_code=0, child_terminal_digest=_child_receipt(owned, 0))
    for index in range(r04.MAX_HISTORY + 2):
        if index % 2:
            operation = f"{index + 1:064x}"
            with r04.lifecycle(a, operation_id=operation):
                pass
        else:
            scope = f"public-sustained-{index:03d}"
            row = _reserve(a, scope=scope)
            _complete(a, row, scope)
    history = r04._state_path() / r04.HISTORY
    compaction = p.decode((history / r04.HISTORY_COMPACTION).read_bytes())
    records = [item for item in history.iterdir()
               if item.name.endswith(".json") and item.name != r04.HISTORY_COMPACTION]
    assert compaction["generation"] >= 2
    assert len(records) == r04.MAX_HISTORY
    assert r04.status(a)["state"] == "completed"


def test_repeated_denied_admissions_do_not_exhaust_local_intents(workspaces, monkeypatch):
    a, b = workspaces
    monkeypatch.setattr(r04, "MAX_LOCAL_INTENTS", 4)
    first = _reserve(a, scope="denied-holder")
    for index in range(12):
        with pytest.raises(p.PolicyError, match="P5_R04_SHARED_SLOT_BUSY"):
            _reserve(b, scope=f"denied-{index:02d}")
    intents = list((b / r04.LOCAL_DOMAIN).glob(r04.LOCAL_INTENT_PREFIX + "*" + r04.LOCAL_INTENT_SUFFIX))
    assert intents == []
    _complete(a, first, "denied-holder")
    second = _reserve(b, scope="denied-after-release")
    _complete(b, second, "denied-after-release")
    assert r04.status(b)["state"] == "completed"


def test_public_mutation_resumes_interrupted_rollover_after_restart(workspaces, monkeypatch):
    a, _ = workspaces
    monkeypatch.setattr(r04, "MAX_HISTORY", 4)
    for index in range(5):
        scope = f"restart-fill-{index}"
        row = _reserve(a, scope=scope)
        _complete(a, row, scope)
    original_unlink = r04.os.unlink
    interrupted = {"value": False}

    def stop_once(name, *args, **kwargs):
        if kwargs.get("dir_fd") is not None and not interrupted["value"]:
            interrupted["value"] = True
            raise OSError("fixture public rollover interruption")
        return original_unlink(name, *args, **kwargs)

    monkeypatch.setattr(r04.os, "unlink", stop_once)
    with pytest.raises(OSError, match="public rollover interruption"):
        _reserve(a, scope="restart-interrupted")
    marker = r04._state_path() / r04.HISTORY / r04.HISTORY_NEXT
    assert marker.exists()
    marker_bytes = marker.read_bytes()
    assert r04.status(a)["reason_codes"] == ["P5_R04_HISTORY_ROLLOVER_UNCERTAIN"]
    assert marker.read_bytes() == marker_bytes
    monkeypatch.setattr(r04.os, "unlink", original_unlink)
    resumed = _reserve(a, scope="restart-resumed")
    _complete(a, resumed, "restart-resumed")
    assert not marker.exists()
    assert r04.status(a)["state"] == "completed"
    # The interrupted pre-publication intent remains as unresolved evidence.
    intents = list((a / r04.LOCAL_DOMAIN).glob(r04.LOCAL_INTENT_PREFIX + "*" + r04.LOCAL_INTENT_SUFFIX))
    assert len(intents) == 1


def test_public_mutation_resumes_interrupted_compaction_publish(workspaces, monkeypatch):
    a, _ = workspaces
    monkeypatch.setattr(r04, "MAX_HISTORY", 4)
    for index in range(5):
        scope = f"publish-fill-{index}"
        row = _reserve(a, scope=scope)
        _complete(a, row, scope)
    original_replace = r04.os.replace
    interrupted = {"value": False}

    def stop_compaction(src, dst, *args, **kwargs):
        if dst == r04.HISTORY_COMPACTION and not interrupted["value"]:
            interrupted["value"] = True
            raise OSError("fixture compaction publish interruption")
        return original_replace(src, dst, *args, **kwargs)

    monkeypatch.setattr(r04.os, "replace", stop_compaction)
    with pytest.raises(OSError, match="compaction publish interruption"):
        _reserve(a, scope="publish-interrupted")
    history = r04._state_path() / r04.HISTORY
    assert (history / r04.HISTORY_NEXT).exists()
    assert (history / r04.HISTORY_COMPACTION_NEXT).exists()
    assert r04.status(a)["reason_codes"] == ["P5_R04_HISTORY_ROLLOVER_UNCERTAIN"]
    monkeypatch.setattr(r04.os, "replace", original_replace)
    resumed = _reserve(a, scope="publish-resumed")
    _complete(a, resumed, "publish-resumed")
    assert not (history / r04.HISTORY_NEXT).exists()
    assert not (history / r04.HISTORY_COMPACTION_NEXT).exists()
    assert r04.status(a)["state"] == "completed"


def test_public_p3_reconcile_routes_to_exact_lifecycle_receipt(workspaces, monkeypatch, capsys):
    a, _ = workspaces
    monkeypatch.setattr("dev_storage_qualification_preflight.git", lambda *_args: SOURCE)
    operation = "b" * 64
    monkeypatch.setattr(r04, "_authoritative_p3_receipt",
                        lambda *_args: (_ for _ in ()).throw(
                            p.PolicyError("P5_R04_P3_TERMINAL_UNPROVEN")))
    with r04.lifecycle(a, operation_id=operation) as claim:
        transaction = claim["transaction_id"]
    terminal = {"operation_id": operation, "outcome": "completed",
                "verification": "verified", "recovery_required": False,
                "receipt": "public-reconcile"}
    monkeypatch.setattr(r04, "_authoritative_p3_receipt", lambda *_args: terminal)
    original = r04.reconcile_lifecycle
    calls = []

    def routed(root, transaction_id):
        calls.append(transaction_id)
        return original(root, transaction_id)

    monkeypatch.setattr(r04, "reconcile_lifecycle", routed)
    monkeypatch.setattr(p, "ROOT", a)
    assert r04.main(["reconcile", "--transaction", transaction]) == 0
    first_output = p.decode(capsys.readouterr().out.encode())
    assert calls == [transaction]
    assert first_output["state"] == "completed"
    assert first_output["terminal_digest"] == p.digest(terminal)
    assert r04.main(["reconcile", "--transaction", transaction]) == 0
    second_output = p.decode(capsys.readouterr().out.encode())
    assert second_output["state"] == "completed"
    assert second_output["terminal_digest"] == p.digest(terminal)


def test_malformed_history_fails_closed_without_replacement(workspaces):
    a, _ = workspaces
    _history_base(a)
    history = r04._state_path() / r04.HISTORY
    (history / ("a" * 32 + ".json")).write_text("not-json\n", encoding="ascii")
    result = r04.status(a)
    assert result["status"] == "blocked"
    assert result["reason_codes"] == ["P5_R04_HISTORY_UNCERTAIN"]


def test_shared_prepublication_gap_rebuilds_only_exact_durable_intent(workspaces, monkeypatch):
    a, _ = workspaces
    original_publish = reservation.publish

    def interrupt(*_args, **_kwargs):
        raise OSError("fixture local publication interruption")

    monkeypatch.setattr(reservation, "publish", interrupt)
    with pytest.raises(OSError, match="local publication interruption"):
        reservation.reserve(a, "docs", [a / "scratch"], scope="run-gap")
    shared = p.decode((r04._state_path() / r04.DOMAIN_SLOT).read_bytes())
    assert shared["state"] == "prepared"
    monkeypatch.setattr(reservation, "publish", original_publish)
    resumed = r04.reconcile(a, shared["transaction_id"])
    assert resumed["state"] == "local_published"
    assert reservation.status(a)["reservation_id"] == shared["local_reservation_id"]
    _complete(a, {"reservation_id": shared["local_reservation_id"]}, "run-gap")
    assert r04.status(a)["state"] == "completed"


def test_missing_prepublication_intent_never_clears_prepared_shared_claim(workspaces, monkeypatch):
    a, b = workspaces
    original_publish = reservation.publish
    monkeypatch.setattr(reservation, "publish", lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("stop")))
    with pytest.raises(OSError):
        reservation.reserve(a, "docs", [a / "scratch"], scope="run-gap-missing")
    shared = p.decode((r04._state_path() / r04.DOMAIN_SLOT).read_bytes())
    intent = a / r04.LOCAL_DOMAIN / (r04.LOCAL_INTENT_PREFIX + shared["local_reservation_id"] + r04.LOCAL_INTENT_SUFFIX)
    intent.unlink()
    monkeypatch.setattr(reservation, "publish", original_publish)
    with pytest.raises(p.PolicyError, match="P5_R04_PUBLICATION_INTENT_MISSING"):
        r04.reconcile(a, shared["transaction_id"])
    with pytest.raises(p.PolicyError, match="P5_R04_SHARED_SLOT_BUSY"):
        _reserve(b, scope="still-blocked")


def test_coordinated_recheck_ignores_unqualified_stage_demand(workspaces, monkeypatch):
    a, _ = workspaces
    row = _reserve(a, scope="run-full-peak")

    def unexpected_stage_demand(*_args, **_kwargs):
        raise AssertionError("coordinated admission must not use stage demand")

    monkeypatch.setattr("dev_storage_r02_measurement.stage_demand", unexpected_stage_demand)
    result = reservation.recheck(a, "docs", row["reservation_id"], [a / "scratch"],
                                scope="run-full-peak", stage="docs:partial",
                                measurement={"required_bytes": 1, "required_inodes": 1})
    assert result["required_bytes"] == reservation.PEAKS["docs"][0]
    assert result["required_inodes"] == reservation.PEAKS["docs"][1]
    assert result["admission_mode"] == "full-peak"
    _complete(a, row, "run-full-peak")


def test_r03_terminal_settlement_survives_advisory_capacity_readback_failure(workspaces, monkeypatch):
    a, _ = workspaces
    with browser.managed_run(a) as (owned, result):
        result.update(exit_code=0, child_terminal_digest=_child_receipt(owned, 0))

        def advisory_capacity_failure(*_args, **_kwargs):
            raise p.PolicyError("P5_PRODUCER_CAPACITY_UNPROVEN")

        monkeypatch.setattr(reservation, "recheck", advisory_capacity_failure)
    assert r04.status(a)["state"] == "completed"
