"""Isolated P5 R03 historical-abandonment disposition regressions."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_child_session as children
import dev_storage_fs as fs
import dev_storage_p5_abandonment as abandonment
import dev_storage_p5_recovery as recovery
import dev_storage_policy as p
import dev_storage_receipts as receipts
import dev_storage_reservation as reservation
from dev_storage_authority import workspace_identity
from dev_storage_receipts import atomic_record, record


AT = "2026-12-26T08:00:00Z"
SOURCE = "a" * 40
CURRENT = "b" * 40
CURRENT_TREE = "c" * 40
BOOT = "d" * 64
TICKS = 12345


def _slot(root):
    return root / reservation.DOMAIN / reservation.SLOT


def _read_slot(root):
    return p.decode(_slot(root).read_bytes())


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    for name in ("POCKETLAB_P4_STANDARD_RESERVATION", "POCKETLAB_P4_REAL_CASE",
                 "POCKETLAB_DEV_TMPDIR", "POCKETLAB_P4_QUALIFICATION_TMPDIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("POCKETLAB_P5_PRODUCER_ADMISSION", "required")
    monkeypatch.setattr(reservation, "LocalObservation", lambda *args: None)
    monkeypatch.setattr(reservation, "reject_tracked", lambda *args: None)
    monkeypatch.setattr(reservation, "now_utc", lambda: AT)
    monkeypatch.setattr(abandonment, "now_utc", lambda: AT)
    monkeypatch.setattr(children, "boot_identity", lambda: BOOT)
    monkeypatch.setattr(children, "process", lambda pid: {
        "pid": pid, "start_ticks": TICKS, "zombie": False})
    monkeypatch.setattr(reservation, "observations", lambda *args: ("linux", [{
        "filesystem_identity": "e" * 64, "free_bytes": 200 * 1024**3,
        "free_inodes": 2_000_000, "total_inodes": 3_000_000}], []))

    def fake_git(_root, *args):
        return SOURCE

    monkeypatch.setattr(reservation, "git", fake_git)
    monkeypatch.setattr(abandonment, "_current_source", lambda _root: {
        "head": CURRENT, "tree": CURRENT_TREE,
        "policy_digest": p.digest(p.load_json(p.CONTRACT / "policy.json")),
    })
    monkeypatch.setattr(abandonment, "_historical_objects_exist", lambda *args: None)
    monkeypatch.setattr(abandonment, "_r04_fence", lambda *args: {
        "status": "unenrolled", "state": "none",
        "execution_authorization": False,
    })
    monkeypatch.setattr(abandonment, "_p3_fence", lambda *args: None)
    return tmp_path


def _create_owner(workspace, monkeypatch):
    run = "f" * 32
    scratch = workspace / "scratch"
    scratch.mkdir()
    row = reservation.reserve(workspace, "source-package", [scratch],
                              scope=run, recovery=True)
    value = _read_slot(workspace)
    adapter = recovery.adapter(value, workspace)
    namespace = workspace / adapter.namespace
    namespace.mkdir(mode=0o700, parents=True, exist_ok=True)
    namespace.chmod(0o700)
    run_root = namespace / run
    run_root.mkdir(mode=0o700, parents=True)
    run_root.chmod(0o700)
    with fs.absolute_dir(workspace) as repo:
        with fs.relative_dir(repo, adapter.namespace) as namespace_fd:
            with fs.relative_dir(namespace_fd, run, private=True) as owned:
                owner = {
                    "schema_version": "pocketlab-lite.p4-developer-package/v1",
                    "record_type": "owner", "producer_id": "source-packaging",
                    "run_id": run, "workspace": workspace_identity(workspace, repo),
                    "root_identity": p.digest(fs.identity(owned)),
                    "source_commit": SOURCE, "source_tree": SOURCE,
                    "created_at": AT, "artifact_class": "developer-source-package",
                    "promotion_supported": False, "reference_complete": False,
                    "execution_authorization": False,
                }
                atomic_record(owned, "owner.json", owner, schema=adapter.schema)
    recovery.bind_owner(workspace, row["reservation_id"], run, producer="source-package")
    value = _read_slot(workspace)
    monkeypatch.setattr(children, "process", lambda pid: None)
    return value, adapter, run


def _add_closure(workspace, value, adapter):
    with adapter.open_run(workspace, value, shared=False) as owned:
        owner = record(owned, "owner.json", adapter.schema)
        owner_digest = p.digest(owner)
        closure = {
            "schema_version": abandonment.CLOSURE_VERSION,
            "record_type": "abandonment-closure",
            "reservation_id": value["reservation_id"],
            "producer_id": value["producer_id"],
            "run_id": value["recovery"]["run_id"],
            "workspace": value["workspace"],
            "owner_digest": owner_digest,
            "source_head": value["source_head"],
            "source_tree": value["source_tree"],
            "root_identity": p.digest(fs.identity(owned)),
            "quiescence": {"status": "verified", "boot": BOOT,
                           "pid": value["recovery"]["pid"]},
            "effect_state": "none", "reference_state": "none", "holds": [],
            "captured_at": AT,
            "owner_measurement": abandonment._measure_owner(owned, owner_digest),
            "retained_allocation": abandonment._measure_owner_allocation(owned),
            "execution_authorization": False,
        }
        atomic_record(owned, abandonment.CLOSURE, closure,
                      schema="p5-r03-abandonment-closure")


def _initialize_p3(workspace):
    with fs.absolute_dir(workspace) as repo:
        with fs.relative_dir(repo, receipts.DOMAIN, create=True, private=True) as domain:
            receipts.initialize_domain(domain)


def _approval(workspace, value, proposal, *, approved_at=AT, purpose=None):
    _initialize_p3(workspace)
    body = {
        "schema_version": abandonment.APPROVAL_VERSION,
        "purpose": purpose or abandonment.APPROVAL_PURPOSE,
        "proposal_id": proposal["proposal_id"],
        "reservation_id": value["reservation_id"],
        "reservation_digest": p.digest(value),
        "nonce": "0" * 64,
        "approved_at": approved_at,
        "expires_at": proposal["expires_at"],
        "negative_authorization": proposal["negative_authorization"],
        "execution_authorization": False,
    }
    body["approval_id"] = p.digest(body)
    path = workspace / "owner-abandonment-approval.json"
    with receipts.open_store(workspace) as store:
        path.write_bytes(p.canonical(store.seal(body)) + b"\n")
    path.chmod(0o600)
    return path


def _eligible_fixture(workspace, monkeypatch):
    value, adapter, _ = _create_owner(workspace, monkeypatch)
    _add_closure(workspace, value, adapter)
    assessed = abandonment.assess(workspace, value["reservation_id"])
    assert assessed["status"] == "abandonment_eligible"
    return value, assessed, _approval(workspace, value, assessed["proposal"])


def test_owner_only_legacy_run_uses_explicit_retrospective_evidence(isolated, monkeypatch):
    value, _adapter, _ = _create_owner(isolated, monkeypatch)
    before = _slot(isolated).read_bytes()

    assessed = abandonment.assess(isolated, value["reservation_id"])

    assert assessed["status"] == "abandonment_eligible"
    assert assessed["proposal"]["original"]["evidence_kind"] == "historical_retrospective"
    assert assessed["proposal"]["original"]["closure_digest"] is None
    assert assessed["evidence"]["evidence_kind"] == "historical_retrospective"
    assert _slot(isolated).read_bytes() == before


def test_retrospective_extra_material_is_blocked_without_mutation(isolated, monkeypatch):
    value, adapter, _ = _create_owner(isolated, monkeypatch)
    run_root = isolated / adapter.namespace / value["recovery"]["run_id"]
    (run_root / "unknown-material").write_bytes(b"uncertain")
    before = _slot(isolated).read_bytes()

    assessed = abandonment.assess(isolated, value["reservation_id"])

    assert assessed["status"] == "abandonment_blocked"
    assert assessed["reason_codes"] == ["P5_R03_ABANDONMENT_EFFECTS_UNCERTAIN"]
    assert _slot(isolated).read_bytes() == before


def test_active_wrapper_blocks_retrospective_assessment(isolated, monkeypatch):
    value, adapter, _ = _create_owner(isolated, monkeypatch)
    monkeypatch.setattr(children, "process", lambda pid: {
        "pid": pid, "start_ticks": TICKS, "zombie": False})

    assessed = abandonment.assess(isolated, value["reservation_id"])

    assert assessed["status"] == "abandonment_blocked"
    assert assessed["reason_codes"] == ["P5_R03_ABANDONMENT_WRITER_ACTIVE"]


def test_eligible_source_changed_path_requires_approval_and_releases_once(isolated, monkeypatch):
    value, assessed, approval = _eligible_fixture(isolated, monkeypatch)
    proposal = assessed["proposal"]
    before = _slot(isolated).read_bytes()
    assert proposal["current"]["source_changed"] is True
    assert proposal["original"]["source_head"] == SOURCE

    result = abandonment.execute(isolated, proposal, approval)

    assert result["status"] == "abandoned"
    final = _read_slot(isolated)
    assert final["state"] == "abandoned"
    assert final["terminal_digest"] is None
    assert final["execution_authorization"] is False
    assert result["receipt"]["successful_completion_established"] is False
    assert result["receipt"]["released_bytes"] == value["peak_bytes"]
    assert not (isolated / reservation.DOMAIN / reservation.ABANDONMENT_PENDING).exists()
    assert final["abandonment_digest"] == p.digest(result["receipt"])
    assert abandonment.execute(isolated, proposal, approval)["status"] == "already_abandoned"
    next_root = isolated / "next-run"
    next_root.mkdir()
    next_run = "e" * 32
    next_reservation = reservation.reserve(
        isolated, "source-package", [next_root], scope=next_run, recovery=False)
    assert next_reservation["reservation_created"] is True
    reservation.complete(isolated, "source-package", next_reservation["reservation_id"],
                         {"run_id": next_run, "outcome": "success"}, scope=next_run)
    assert _read_slot(isolated)["state"] == "completed"
    assert (isolated / reservation.DOMAIN /
            reservation.abandonment_receipt_name(value["reservation_id"])).is_file()
    assert _slot(isolated).read_bytes() != before


def test_approval_delay_uses_immutable_proposal_lifetime(isolated, monkeypatch):
    value, adapter, _ = _create_owner(isolated, monkeypatch)
    _add_closure(isolated, value, adapter)
    assessed = abandonment.assess(isolated, value["reservation_id"])
    approval = _approval(
        isolated, value, assessed["proposal"], approved_at="2026-12-26T08:30:00Z")
    monkeypatch.setattr(abandonment, "now_utc", lambda: "2026-12-26T09:00:00Z")

    result = abandonment.execute(isolated, assessed["proposal"], approval)

    assert result["status"] == "abandoned"
    assert result["receipt"]["recorded_at"] == "2026-12-26T09:00:00Z"


def test_expired_or_wrong_purpose_approval_never_settles(isolated, monkeypatch):
    value, adapter, _ = _create_owner(isolated, monkeypatch)
    _add_closure(isolated, value, adapter)
    assessed = abandonment.assess(isolated, value["reservation_id"])
    expired = _approval(isolated, value, assessed["proposal"])
    monkeypatch.setattr(abandonment, "now_utc", lambda: "2026-12-26T10:00:00Z")

    with pytest.raises(p.PolicyError, match="P5_R03_ABANDONMENT_APPROVAL_EXPIRED"):
        abandonment.execute(isolated, assessed["proposal"], expired)
    assert _read_slot(isolated)["state"] == "active"


def test_wrong_purpose_approval_never_settles(isolated, monkeypatch):
    value, adapter, _ = _create_owner(isolated, monkeypatch)
    _add_closure(isolated, value, adapter)
    assessed = abandonment.assess(isolated, value["reservation_id"])
    wrong = _approval(isolated, value, assessed["proposal"], purpose="other-purpose")
    with pytest.raises(p.PolicyError, match="P5_R03_ABANDONMENT_APPROVAL_INVALID"):
        abandonment.execute(isolated, assessed["proposal"], wrong)


def test_changed_evidence_and_conflicting_replay_are_rejected(isolated, monkeypatch):
    value, adapter, _ = _create_owner(isolated, monkeypatch)
    _add_closure(isolated, value, adapter)
    assessed = abandonment.assess(isolated, value["reservation_id"])
    approval = _approval(isolated, value, assessed["proposal"])
    run_root = isolated / adapter.namespace / value["recovery"]["run_id"]
    owner_path = run_root / "owner.json"
    owner = p.decode(owner_path.read_bytes())
    owner["created_at"] = "2026-12-26T08:01:00Z"
    owner_path.write_bytes(p.canonical(owner) + b"\n")

    with pytest.raises(p.PolicyError, match="P5_R03_ABANDONMENT_OWNER_CHANGED"):
        abandonment.execute(isolated, assessed["proposal"], approval)
    assert _read_slot(isolated)["state"] == "active"


def test_conflicting_replay_is_rejected(isolated, monkeypatch):
    value, assessed, approval = _eligible_fixture(isolated, monkeypatch)
    result = abandonment.execute(isolated, assessed["proposal"], approval)
    assert result["status"] == "abandoned"
    conflicting = dict(assessed["proposal"])
    conflicting["expires_at"] = "2026-12-26T11:00:00Z"
    conflicting["proposal_id"] = p.digest({
        key: item for key, item in conflicting.items() if key != "proposal_id"})
    with pytest.raises(p.PolicyError, match="P5_R03_ABANDONMENT_PROPOSAL_CHANGED"):
        abandonment.execute(isolated, conflicting, approval)


def test_publication_pending_replays_exact_receipt_after_slot_publish(isolated, monkeypatch):
    value, assessed, approval = _eligible_fixture(isolated, monkeypatch)
    proposal = assessed["proposal"]
    original_publish = reservation.publish

    def publish_then_interrupt(fd, expected):
        original_publish(fd, expected)
        raise OSError("simulated interruption after reservation publication")

    monkeypatch.setattr(reservation, "publish", publish_then_interrupt)
    with pytest.raises(OSError, match="simulated interruption"):
        abandonment.execute(isolated, proposal, approval)

    pending_path = isolated / reservation.DOMAIN / reservation.ABANDONMENT_PENDING
    pending = p.decode(pending_path.read_bytes())
    assert _read_slot(isolated)["state"] == "abandoned"
    monkeypatch.setattr(reservation, "publish", original_publish)

    replay = abandonment.execute(isolated, proposal, approval)

    assert replay["status"] == "abandoned"
    assert replay["receipt"]["transaction_id"] == pending["receipt"]["transaction_id"]
    assert not pending_path.exists()
    with reservation.gate(isolated, shared=True, allow_pending=True,
                          coordination=False) as (fd, workspace):
        final = reservation.current(fd, workspace)
        assert abandonment.verify_recorded_abandonment(fd, final) == replay["receipt"]
