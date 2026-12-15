"""Private invocation fixtures; mocked Git/capacity/P3 authority only."""
import argparse
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_maintenance as m
import dev_storage_policy as p

AT = "2026-12-05T10:00:00Z"


def configure_workspace(root, monkeypatch):
    monkeypatch.setattr(m, "workspace_identity", lambda *args: "a" * 64)
    import dev_storage_reservation as reservation
    monkeypatch.setattr(reservation, "workspace_identity", lambda *args: "a" * 64)
    monkeypatch.setattr(m, "reject_tracked", lambda *args: None)
    monkeypatch.setattr(m, "git", lambda *args: "b" * 40)
    monkeypatch.setattr(m, "now_utc", lambda: AT)
    monkeypatch.setattr(m, "qualification_context", lambda: None)
    monkeypatch.setattr(m, "fence", lambda root: "P5_AUTHORITY_DOMAIN_UNAVAILABLE")
    monkeypatch.setattr(m.capacity, "workspace_observation", lambda *args: {
        "platform": "linux", "physical_host_status": "not_applicable",
        "source": {"free_bytes": 64, "observed_at": AT, "measurement_status": "current",
                   "confidence": "verified", "origin": "fstatvfs", "scope": "fixture",
                   "inode_total": 100, "inode_free": 90},
        "guest": None, "physical_host": None})
    monkeypatch.delenv("POCKETLAB_DEV_ARCHIVE_ROOT", raising=False)
    return root


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    return configure_workspace(tmp_path, monkeypatch)


def dispatch(root, command, mode="observe", trigger="manual"):
    return m.dispatch(root, argparse.Namespace(command=command, mode=mode, trigger=trigger))


def test_status_and_preview_do_not_create_state(workspace):
    status = dispatch(workspace, "status")
    assert status["latest"] is None
    result = dispatch(workspace, "preview")
    assert result["execution_authorization"] is False
    assert result["inventory_complete"] is False
    # A complete proof that all namespaces are absent is a real zero.
    # An incomplete observation must still be unknown.
    if result["accounting"]["complete"]:
        assert result["managed_allocated_bytes"] == 0
        assert result["managed_pressure"] == "low"
    else:
        assert result["managed_pressure"] == "unknown"
    assert list(workspace.iterdir()) == []


def test_all_modes_no_automatic_effect_and_pause(workspace):
    observe = dispatch(workspace, "run", "observe")
    assisted = dispatch(workspace, "run", "assisted")
    automatic = dispatch(workspace, "run", "automatic")
    for result in (observe, assisted, automatic):
        p.validate_schema("p5-maintenance-result", result)
        assert result["effects"] == [] and result["receipt_ids"] == []
        assert not result["operational_trust"] and not result["qualification_granted"]
    assert automatic["status"] == "blocked"
    assert "P5_STANDING_AUTHORIZATION_UNSUPPORTED" in automatic["reason_codes"]
    dispatch(workspace, "pause")
    assert dispatch(workspace, "run")["reason_codes"] == ["P5_PAUSED"]
    dispatch(workspace, "resume")
    assert dispatch(workspace, "run", trigger="scheduled")["reason_codes"] == ["P5_SCHEDULE_DISABLED"]
    assert not (workspace / ".pocketlab-dev/storage-p3").exists()


def test_recovery_fence_takes_priority(workspace, monkeypatch):
    monkeypatch.setattr(m, "fence", lambda root: "P3_UNRESOLVED_OPERATION")
    result = dispatch(workspace, "run", "automatic")
    assert result["status"] == "recovery_required"
    assert result["effects"] == []


def test_dirty_revision_change_is_not_lost(workspace):
    dispatch(workspace, "run")
    assert m.notify(workspace, "browser")
    with m.domain(workspace, shared=True) as (_, fd, identity):
        first = m.read_dirty(fd, identity)["browser"]["revision"]
    assert m.notify(workspace, "browser")
    with m.domain(workspace, shared=True) as (_, fd, identity):
        second = m.read_dirty(fd, identity)["browser"]["revision"]
    assert first != second
    assert not (workspace / ".pocketlab-dev/storage-p3").exists()


def test_exhausted_empty_namespaces_do_not_starve_remaining_discovery(workspace, monkeypatch):
    """Stable empty scopes cannot consume the bounded discovery turns."""
    attempts = []
    original = m.observe

    def observed(*args, **kwargs):
        result = original(*args, **kwargs)
        attempts.append(result[-1])
        return result

    monkeypatch.setattr(m, "observe", observed)
    paths = build_r01_fixture(workspace, monkeypatch, 544)
    expected = independent_fixture_bytes(workspace, paths)
    results = [dispatch(workspace, "run") for _ in range(4)]

    assert attempts == [10, 10, 10, 10]
    assert all(not result["effects"] and not result["execution_authorization"]
               for result in results)
    assert results[-1]["managed_allocated_bytes"] is None
    assert results[-1]["accounting"]["verified_records"] == 40
    assert expected > 0


def test_forged_local_binding_is_not_permissive(workspace):
    dispatch(workspace, "pause")
    _, _, digest = m.policy_context()
    with m.domain(workspace, create=True) as (_, fd, identity):
        body = {"schema_version": m.VERSION, "workspace": "e" * 64,
                "policy_digest": digest, "config": m.load_defaults()}
        m.replace_record(fd, m.OVERRIDE, body, limit=16384)
    with pytest.raises(p.PolicyError, match="P5_CONFIG_BINDING_INVALID"):
        dispatch(workspace, "run")


def test_scheduled_cadence_survives_manual_observation(workspace, monkeypatch):
    dispatch(workspace, "run")
    _, _, digest = m.policy_context()
    with m.domain(workspace, create=True) as (_, fd, identity):
        config = m.load_defaults()
        config["schedule_enabled"] = True
        m.replace_record(fd, m.OVERRIDE, {"schema_version": m.VERSION, "workspace": identity,
            "policy_digest": digest, "config": config}, limit=16384)
    first = dispatch(workspace, "run", trigger="scheduled")
    assert first["freshness"] == "current"
    monkeypatch.setattr(m, "now_utc", lambda: "2026-12-05T11:00:00Z")
    dispatch(workspace, "run")
    result = dispatch(workspace, "run", trigger="scheduled")
    assert result["reason_codes"] == ["P5_SCHEDULE_COALESCED"]
    assert not result["effects"]


def build_r01_fixture(workspace, monkeypatch, count=544):
    """Fixture-only synthetic authority; real coordinator, policy, filesystem and ledger."""
    import os
    from dev_storage_fs import absolute_dir, parent_dir, open_member, identity
    import dev_storage_adapters as adapters
    import dev_storage_inventory as inv
    import dev_storage_summary_authority as summary
    import dev_storage_pagination as pagination
    namespaces = ("browser-summaries", "docs-summaries")
    if not 1 <= count <= 8193:
        raise ValueError("R01 fixture scale limit")
    paths, lookup = {}, {}
    policy, registry, _ = m.policy_context()
    owners = p.validate_policy(policy, registry)
    for lane, (namespace, producer) in enumerate(zip(namespaces, ("browser-tests", "pocketlab-lite.docs-playwright"))):
        for index in range((count + 1 - lane) // 2):
            run = f"{index:032x}"
            path = workspace / inv.NAMESPACES[namespace][0] / run / "summary.json"
            path.parent.mkdir(parents=True, mode=0o700)
            path.write_bytes(b"x" * 4096)
            owner = path.parent / "owner.json"
            owner.write_text("synthetic fixture, not producer authority")
            relative = str(owner.relative_to(workspace))
            paths[relative] = (producer, run, path)
            lookup[(producer, run)] = relative

    def selected(root, relatives, at):
        rows = []
        for relative in relatives:
            if relative not in paths or not (root / relative).is_file():
                rows.append(adapters.unknown(relative, at, "missing"))
                continue
            producer, run, path = paths[relative]
            with absolute_dir(root) as repo, parent_dir(repo, relative) as (parent, leaf):
                with open_member(parent, leaf) as fd:
                    marker = os.read(fd, 128)
            present = path.is_file()
            row = adapters.facts_row(producer, run, str(path.relative_to(root)),
                "regenerable_scratch", at, schema=summary.VERSION, source="a" * 64,
                state="completed", outcome="success", original="completed",
                existence="present" if present else "absent", ownership="verified", containment="verified",
                sensitivity="routine", anchor=at, evidence=["b" * 64],
                signals={**dict.fromkeys(p.SIGNAL_REASONS, False), "audit_hold": marker == b"hold"})
            row.update(reference_complete=True, regeneration_verified=True, storage_tier="local_working")
            rows.append(row)
        return {"artifacts": rows, "references": []}

    class SyntheticManager:
        def __init__(self, root, *, producer_id, artifact_class, **kwargs):
            self.root, self.producer = root, producer_id

        def accounting_observation(self, run, *, at, deadline):
            relative = lookup[(self.producer, run)]
            row = selected(self.root, [relative], at)["artifacts"][0]
            logical = row["logical_path"]
            with absolute_dir(self.root) as repo, parent_dir(repo, logical) as (parent, leaf):
                with open_member(parent, leaf, metadata_only=True) as fd:
                    st, inode = os.fstat(fd), p.digest(identity(fd))
            row["measurement"].update(apparent_bytes=st.st_size, allocated_bytes=st.st_blocks * 512,
                measured_scope="exact", measurement_status="current",
                allocation_identity=inode, disjoint=True, reason=None)
            decision = p.decide(row, policy, *owners, [], p.instant(at))
            return decision, [[inode, st.st_blocks * 512, logical]]

    monkeypatch.setattr(adapters, "observe_selected", selected)
    monkeypatch.setattr(m, "Manager", SyntheticManager)
    return paths


def independent_fixture_bytes(workspace, paths):
    """Independent stat oracle; scope is payload files only, not metadata dirs."""
    seen, total = set(), 0
    for relative, (_, _, path) in paths.items():
        if not path.is_file() or not (workspace / relative).is_file():
            continue
        if (workspace / relative).read_bytes() == b"hold":
            continue
        st = path.stat()
        key = (st.st_dev, st.st_ino)
        if key not in seen:
            seen.add(key)
            total += st.st_blocks * 512
    return total


@pytest.mark.parametrize("mode", ["observe", "assisted"])
def test_r01_coordinator_nonempty_cross_cycle(workspace, monkeypatch, mode):
    from dev_storage_fs import absolute_dir
    import dev_storage_pagination as pagination
    with absolute_dir(workspace) as fd:
        if pagination.mount_details(fd)["filesystem"] != "ext4":
            pytest.skip("R01 oversized native coordinator requires ext4")
    paths = build_r01_fixture(workspace, monkeypatch)
    expected = independent_fixture_bytes(workspace, paths)
    first = dispatch(workspace, "run", mode=mode)
    assert first["managed_allocated_bytes"] is None
    assert first["managed_pressure"] == "unknown"
    for _ in range(200):
        result = dispatch(workspace, "run", mode=mode)
        assert result["execution_authorization"] is False
        assert not result["effects"] and not result["receipt_ids"]
        if result["accounting"]["complete"]:
            break
        assert result["managed_pressure"] != "low"
    assert result["accounting"]["complete"]
    assert result["managed_allocated_bytes"] == expected > 0
    status = dispatch(workspace, "status")
    assert status["latest"]["managed_allocated_bytes"] is None
    assert status["latest"]["managed_pressure"] == "unknown"
    assert all(path.is_file() for _, _, path in paths.values())


def test_dirty_hint_revalidates_proof_without_restarting_membership_generation(workspace, monkeypatch):
    """A nested dirty hint must not discard unchanged namespace membership."""
    paths = build_r01_fixture(workspace, monkeypatch, 100)
    expected = independent_fixture_bytes(workspace, paths)
    base_manager = m.Manager
    calls = []

    class CountingManager(base_manager):
        def accounting_observation(self, run, *, at, deadline):
            calls.append(run)
            return super().accounting_observation(run, at=at, deadline=deadline)

    monkeypatch.setattr(m, "Manager", CountingManager)
    for _ in range(100):
        result = dispatch(workspace, "run")
        if result["accounting"]["complete"]:
            break
    assert result["accounting"]["complete"]
    before_hint = len(calls)
    assert m.notify(workspace, "browser-summaries")
    hinted = dispatch(workspace, "run")
    assert hinted["accounting"]["complete"]
    assert hinted["managed_allocated_bytes"] == expected
    assert len(calls) == before_hint

    changed = next(iter(paths.values()))[2]
    changed.write_bytes(b"m" * 8192)
    invalidated = dispatch(workspace, "run")
    assert not invalidated["accounting"]["complete"]
    repaired = dispatch(workspace, "run")
    assert repaired["accounting"]["complete"]
    assert len(calls) > before_hint


def test_namespace_stamp_rebases_retained_members_before_absence_reconciliation(workspace, monkeypatch):
    """A one-run replacement must not remeasure every unchanged sibling."""
    import os

    paths = build_r01_fixture(workspace, monkeypatch, 256)
    for _ in range(100):
        result = dispatch(workspace, "run")
        if result["accounting"]["complete"]:
            break
    assert result["accounting"]["complete"]

    _, (_, _, path) = next(iter(paths.items()))
    replacement = path.with_name("fixture-replacement")
    replacement.write_bytes(b"r" * 12288)
    os.replace(replacement, path)
    changed = dispatch(workspace, "run")
    assert not changed["accounting"]["complete"]
    path.unlink()
    path.parent.joinpath("owner.json").unlink()
    path.parent.rmdir()

    for attempts in range(1, 6):
        result = dispatch(workspace, "run")
        if result["accounting"]["complete"]:
            break
    assert result["accounting"]["complete"], {
        "attempts": attempts,
        "accounting": {key: result["accounting"].get(key) for key in
                        ("complete", "verified_records", "unresolved_records",
                         "rows_updated", "rows_retired", "namespace_states")},
        "reason_codes": result["reason_codes"],
    }
    assert result["managed_allocated_bytes"] == independent_fixture_bytes(workspace, paths)
    assert attempts <= 2


@pytest.mark.parametrize("sqlite_code,expected", [
    (13, "P5_ACCOUNTING_CAPACITY"), (5, "P5_ACCOUNTING_LOCK_BUSY"),
    (6, "P5_ACCOUNTING_LOCK_BUSY"), (9, "P5_ACCOUNTING_DEADLINE"),
])
def test_r01_sqlite_resource_deferral_preserves_prior_publication(workspace, monkeypatch,
                                                               sqlite_code, expected):
    """Deterministic SQLite fault model after a previous committed publication."""
    import sqlite3
    first = dispatch(workspace, "run")
    def fail(*args, **kwargs):
        error = sqlite3.OperationalError("disposable injected failure")
        error.sqlite_errorcode = sqlite_code
        raise error
    monkeypatch.setattr(m, "run_observation", fail)
    result = dispatch(workspace, "run")
    assert result["status"] == "deferred"
    assert result["reason_codes"] == [expected]
    assert result["managed_allocated_bytes"] is None
    assert result["managed_pressure"] == "unknown"
    status = dispatch(workspace, "status")
    assert status["latest"]["run_id"] == first["run_id"]
    assert status["latest"]["managed_allocated_bytes"] is None


@pytest.mark.parametrize("writer_mode, contender_command, contender_mode", [
    ("observe", "run", "observe"), ("observe", "run", "assisted"),
    ("observe", "status", "observe"), ("assisted", "status", "observe"),
])
def test_r01_coordinator_real_process_lease(workspace, monkeypatch, writer_mode,
                                            contender_command, contender_mode):
    """Real P5 directory lease; controlled barrier before ledger publication."""
    import multiprocessing
    dispatch(workspace, "run")
    ctx = multiprocessing.get_context("fork")
    ready, release = ctx.Event(), ctx.Event()
    original = m.run_observation

    def writer():
        def delayed(*args, **kwargs):
            ready.set()
            if not release.wait(10):
                raise RuntimeError("fixture barrier timed out")
            return original(*args, **kwargs)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(m, "run_observation", delayed)
            result = dispatch(workspace, "run", writer_mode)
            assert not result["effects"] and not result["execution_authorization"]

    child = ctx.Process(target=writer)
    child.start()
    try:
        assert ready.wait(10)
        with pytest.raises(p.PolicyError, match="P3_LOCK_BUSY"):
            dispatch(workspace, contender_command, contender_mode)
    finally:
        release.set()
        child.join(35)
        if child.is_alive():
            child.kill()
            child.join(5)
    assert child.exitcode == 0
    latest = dispatch(workspace, "status")["latest"]
    assert latest is not None and latest["mode"] == writer_mode
    assert not latest["execution_authorization"] and not latest["effects"]
    following = dispatch(workspace, "run")
    assert following["run_id"] != latest["run_id"]
    assert not following["effects"]


def test_r01_dirty_notification_during_publication(workspace):
    """A concurrent producer hint cannot be overwritten by P5 publication."""
    import multiprocessing
    import dev_storage_accounting_sqlite as db
    dispatch(workspace, "run")
    assert m.notify(workspace, "browser")
    with m.domain(workspace, shared=True) as (_, fd, identity):
        before = m.read_dirty(fd, identity)["browser"]["revision"]
    ctx = multiprocessing.get_context("fork")
    ready, release = ctx.Event(), ctx.Event()
    original = db.Ledger.publish

    def writer():
        def delayed(self, value):
            ready.set()
            if not release.wait(10):
                raise RuntimeError("fixture barrier timed out")
            return original(self, value)
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(db.Ledger, "publish", delayed)
            result = dispatch(workspace, "run")
            assert not result["effects"]

    child = ctx.Process(target=writer)
    child.start()
    try:
        assert ready.wait(10)
        assert m.notify(workspace, "browser")
    finally:
        release.set()
        child.join(35)
        if child.is_alive():
            child.kill()
            child.join(5)
    assert child.exitcode == 0
    with m.domain(workspace, shared=True) as (_, fd, identity):
        after = m.read_dirty(fd, identity)["browser"]["revision"]
    assert before != after
    latest = dispatch(workspace, "status")["latest"]
    assert latest["managed_allocated_bytes"] is None
    assert latest["managed_pressure"] != "low"
    dispatch(workspace, "run")
    with m.domain(workspace, shared=True) as (_, fd, identity):
        assert m.read_dirty(fd, identity)["browser"]["revision"] == after
