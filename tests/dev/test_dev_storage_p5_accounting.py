"""R01 source fixtures. All workspaces are synthetic and disposable.

Run on WSL2 ext4 for the native-cookie scenario. No operational producer,
NAS, scheduler, real receipt or lifecycle effect is involved.
"""
from pathlib import Path
import resource
import sys
import time
import tracemalloc

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_accounting as a
import dev_storage_inventory as inv
import dev_storage_maintenance as m
import dev_storage_pagination as page
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, relative_dir, measure

AT = "2026-12-05T10:00:00Z"
LATER = "2026-12-05T11:00:00Z"
AGE = 86400
BIND = "b" * 64
GEN = "a" * 32
RUN = "1" * 32
NEXT = "2" * 32
NS = "browser-summaries"
GIB = 1024 ** 3


def deadline():
    return time.monotonic() + 10


def test_observe_cache_publication_does_not_invalidate_absent_namespace(tmp_path):
    """The optional sibling cache cannot starve the next P5 discovery page."""
    pocketlab = tmp_path / ".pocketlab-dev"
    pocketlab.mkdir(mode=0o700)
    with absolute_dir(tmp_path) as repo:
        before = page.scope_stamp(repo, "browser-report-trees")
        cache_dir = pocketlab / "storage-insights"
        cache_dir.mkdir(mode=0o700)
        (cache_dir / "observations.json").write_bytes(b"derived convenience data")
        assert page.scope_stamp(repo, "browser-report-trees") == before
        (cache_dir / "observations.json").unlink()
        cache_dir.rmdir()
        cache_dir.symlink_to(tmp_path)
        assert page.scope_stamp(repo, "browser-report-trees") is None


def enumeration():
    return {name: {"generation": GEN} for name in inv.NAMESPACES}


def coverage(state="enumerated"):
    return dict.fromkeys(inv.NAMESPACES, state)


def decision(index=0, *, name=NS, path=None, physical=None, size=GIB, protection="retain",
             kind="regenerable_scratch", existence="present", ownership="verified"):
    logical = path or inv.NAMESPACES[name][0] + f"/{index:032x}/summary.json"
    run = f"{index:032x}"
    return {"artifact_id": p.digest([logical, run]), "logical_path": logical,
            "producer_id": "browser-tests", "producer_run_id": run,
            "record_type": "exact", "artifact_type": kind, "source_identity": "c" * 64,
            "reason_codes": [], "evidence_refs": [], "reference_ids": [], "missing_evidence": [],
            "lifecycle_state": "completed", "sensitivity": "routine",
            "protection": protection, "proposed_storage_tier": "local_working",
            "ownership": ownership, "existence": existence,
            "measurement": {"observed_at": AT, "allocation_identity": physical or p.digest(logical),
                            "allocated_bytes": size, "apparent_bytes": size,
                            "measurement_status": "current", "measured_scope": "exact",
                            "disjoint": True}}


def merge(ledger, rows, *, run=RUN, states=None, name=NS, exact=None):
    return a.merge(ledger, BIND, states or enumeration(), rows,
                   {row["artifact_id"]: name for row in rows}, run, exact or {})


def projection(ledger, *, run=RUN, states=None, scopes=None, at=AT):
    return a.project(ledger, states or enumeration(), scopes or coverage(),
                     run, at, AGE, deadline())


def test_unobserved_empty_is_unknown_but_observed_empty_is_zero():
    ledger = a.new(BIND)
    unknown = projection(ledger, scopes=coverage("not_observed"))
    assert unknown["managed_allocated_bytes"] is None
    assert unknown["managed_lower_bound"] is None
    assert unknown["complete"] is False
    empty = projection(ledger)
    assert empty["complete"] is True
    assert empty["managed_allocated_bytes"] == empty["managed_lower_bound"] == 0
    incomplete = a.project(ledger, {}, {}, RUN, AT, AGE, deadline())
    assert incomplete["complete"] is False


def test_partial_high_and_low_boundary_use_existing_policy():
    policy, _, _ = m.policy_context()
    budget = policy["budgets"]
    assert budget["managed_bytes"] == 32 * GIB
    high = (budget["managed_bytes"] * budget["high_percent"] + 99) // 100
    low = budget["managed_bytes"] * budget["low_percent"] // 100
    assert m.hysteresis(high, budget) == "high"
    assert m.hysteresis(high - 1, budget) == "between"
    assert m.hysteresis(low, budget, "high") == "low"
    assert m.hysteresis(low + 1, budget, "high") == "high"
    scopes = coverage("partial")
    small = projection(merge(None, [decision(size=5 * GIB)]), scopes=scopes)
    large = projection(merge(None, [decision(size=30 * GIB)]), scopes=scopes)
    assert small["managed_allocated_bytes"] is large["managed_allocated_bytes"] is None
    assert small["managed_lower_bound"] == 5 * GIB
    assert large["managed_lower_bound"] == 30 * GIB
    # P5 only sends a partial lower bound to hysteresis if high is proven.
    for result, expected in ((small, "unknown"), (large, "high")):
        bound = result["managed_lower_bound"]
        used = bound if m.hysteresis(bound, budget) == "high" else None
        assert m.hysteresis(used, budget) == expected


def test_cross_invocation_samples_retained_and_replay_replaces():
    first = merge(None, [decision(0)])
    second = merge(first, [decision(1)], run=NEXT)
    replay = merge(second, [decision(1)], run=NEXT)
    assert list(a.records(second)) == list(a.records(replay))
    assert len(list(a.records(replay))) == 2
    report = projection(replay, run=NEXT)
    assert report["sampled_managed_bytes"] == 2 * GIB
    assert report["managed_lower_bound"] == GIB
    assert report["managed_allocated_bytes"] is None
    assert report["complete"] is False  # earlier exact authority not revalidated


def test_same_inode_and_parent_child_across_pages_and_namespaces():
    x = decision(0, path="x/root", physical="f" * 64)
    y = decision(1, path="x/root/child", physical="e" * 64)
    z = decision(2, path="other", physical="f" * 64)
    ledger = merge(None, [x])
    ledger = merge(ledger, [y], run=NEXT)
    ledger = merge(ledger, [z], run=NEXT, name="docs-summaries")
    result = projection(ledger, run=NEXT)
    assert result["excluded_records"] == 3
    assert result["sampled_managed_bytes"] is None
    assert result["managed_lower_bound"] is None
    assert result["complete"] is False


def test_exact_replacement_preserves_p2_protection_and_no_duplicate():
    raw = decision(0, ownership="partial", protection="unknown")
    exact = {**raw, "artifact_id": "d" * 64, "ownership": "verified", "protection": "retain"}
    ledger = merge(None, [raw], exact={raw["logical_path"]: exact})
    assert len(list(a.records(ledger))) == 1
    assert projection(ledger)["managed_lower_bound"] == GIB
    held = {**exact, "protection": "protected", "reason_codes": ["OPERATOR_PIN"]}
    ledger = merge(ledger, [raw], exact={raw["logical_path"]: held}, run=NEXT)
    result = projection(ledger, run=NEXT)
    assert result["sampled_managed_bytes"] is None
    assert result["sampled_protected_bytes"] == GIB
    assert len(list(a.records(ledger))) == 1


def test_generation_change_stale_and_deleted_metadata_are_not_zero():
    ledger = merge(None, [decision()])
    states = enumeration()
    states[NS] = {"generation": NEXT}
    report = projection(ledger, states=states, run=NEXT)
    assert report["unresolved_records"] == 1
    assert report["managed_allocated_bytes"] is None
    assert report["managed_lower_bound"] is None
    unavailable = coverage()
    unavailable[NS] = "unavailable"
    assert projection(ledger, scopes=unavailable)["complete"] is False
    new_binding = a.merge(ledger, "e" * 64, states, [], {}, NEXT, {})
    assert new_binding["generation"] != ledger["generation"]
    assert list(a.records(new_binding)) == []


def test_confirmed_absence_only_reconciles_derived_record(monkeypatch, tmp_path):
    ledger = merge(None, [decision()])
    states = enumeration()
    states[NS] = {"generation": NEXT}
    policy, registry, _ = m.policy_context()
    class Observer:
        def __init__(self, root):
            pass
        def existence(self, logical):
            return "present", "verified"
    monkeypatch.setattr(a.adapters, "LocalObservation", Observer)
    same = a.reconcile_absent(ledger, states, coverage(), tmp_path, policy, registry, 10, deadline())
    assert len(list(a.records(same))) == 1
    monkeypatch.setattr(Observer, "existence", lambda self, logical: ("absent", "verified"))
    gone = a.reconcile_absent(same, states, coverage(), tmp_path, policy, registry, 10, deadline())
    assert list(a.records(gone)) == []
    assert list(tmp_path.iterdir()) == []


def test_state_cap_fails_closed(monkeypatch):
    ledger = merge(None, [decision()])
    monkeypatch.setattr(a, "MAX_RECORDS", 1)
    bounded = merge(ledger, [decision(1)])
    assert bounded["capacity_exhausted"] is True
    assert len(list(a.records(bounded))) == 1
    assert projection(bounded)["complete"] is False


def test_native_cookie_pages_above_old_enumeration_cap(tmp_path):
    parent = tmp_path / inv.NAMESPACES[NS][0]
    parent.mkdir(parents=True)
    with absolute_dir(tmp_path) as repo, relative_dir(repo, inv.NAMESPACES[NS][0]) as fd:
        if page.mount_details(fd)["filesystem"] != "ext4":
            pytest.skip("Native R01 cookie qualification requires ext4 (WSL2 target)")
    count = inv.MAX_ENUM * 5
    for i in range(count):
        (parent / f"{i:032x}").mkdir()
    observed = []
    state = None
    with absolute_dir(tmp_path) as repo:
        for _ in range(count + 2):
            rows, state, end, eof, note = page.batch(repo, NS, state, None, AT, AGE, 32, deadline())
            assert note is None
            assert len(rows) <= 32
            if not page.finalize(repo, NS, state, end, eof, deadline()):
                assert state.pop("_restart", False)
                observed.clear()
                continue
            observed.extend(path for _, path in rows)
            if eof:
                break
        assert state["exhausted"]
        assert len(observed) == len(set(observed)) == count
        assert set(observed) == {inv.NAMESPACES[NS][0] + f"/{i:032x}/owner.json" for i in range(count)}
        old = state["generation"]
        (parent / ("f" * 32)).mkdir()
        _, state, _, _, note = page.batch(repo, NS, state, "d" * 32, LATER, AGE, 32, deadline())
        assert note is None and state["generation"] != old


def test_unsupported_large_namespace_is_not_complete(tmp_path, monkeypatch):
    parent = tmp_path / inv.NAMESPACES[NS][0]
    parent.mkdir(parents=True)
    for i in range(inv.MAX_ENUM + 1):
        (parent / f"{i:032x}").mkdir()
    monkeypatch.setattr(page, "mount_details", lambda fd: {
        "filesystem": "overlay", "mount_identity": "a" * 64})
    with absolute_dir(tmp_path) as repo:
        rows, state, end, eof, note = page.batch(repo, NS, None, None, AT, AGE, 32, deadline())
    assert not rows and state is None and end is None and not eof
    assert note == "P5_ENUMERATION_INCOMPLETE"


def test_dirty_change_and_invalid_cookie(tmp_path, monkeypatch):
    parent = tmp_path / inv.NAMESPACES[NS][0]
    parent.mkdir(parents=True)
    monkeypatch.setattr(page, "mount_details", lambda fd: {
        "filesystem": "ext4", "mount_identity": "a" * 64})
    for name in ("a" * 32, "b" * 32):
        (parent / name).mkdir()
    def kernel(fd, cursor, end, *, seek=True):
        if not seek:
            return [], True
        return [("a" * 32, "12"), ("b" * 32, "24")], False
    monkeypatch.setattr(page, "_kernel_entries", kernel)
    with absolute_dir(tmp_path) as repo:
        _, state, end, _, note = page.batch(repo, NS, None, None, AT, AGE, 1, deadline())
        assert note is None
        state["cursor"] = end
        original = state["generation"]
        state["cursor"] = "-1"
        assert page.batch(repo, NS, state, None, AT, AGE, 1, deadline())[-1] == "P5_DIRECTORY_CURSOR_INVALID"
        _, revised, _, _, note = page.batch(repo, NS, state, "d" * 32, AT, AGE, 1, deadline())
        assert note is None and revised["generation"] != original
        assert a.current_scopes(repo, {NS: revised}, {NS: {"revision": "e" * 32}}, AT, AGE)[NS] == "invalidated"


def test_sparse_and_hardlink_measurement_never_claims_reclamation(tmp_path):
    path = tmp_path / "sparse"
    with path.open("wb") as f:
        f.truncate(16 * 1024 * 1024)
    with absolute_dir(tmp_path) as repo:
        measured = measure(repo, "sparse")
        assert measured["complete"]
        assert measured["allocated_bytes"] == path.stat().st_blocks * 512
        assert measured["apparent_bytes"] == path.stat().st_size
        (tmp_path / "alias").hardlink_to(path)
        assert not measure(repo, "sparse")["complete"]
        (tmp_path / "symlink").symlink_to(path)
        assert not measure(repo, "symlink")["complete"]


def test_interrupted_private_publication_preserves_old_record(tmp_path):
    tmp_path.chmod(0o700)
    with absolute_dir(tmp_path) as fd:
        m.publish_latest(fd, {"revision": 1})
        temp = tmp_path / ".next-latest.json"
        temp.write_text("partial")
        temp.chmod(0o600)
        assert m.record(fd, m.LATEST)["revision"] == 1
        m.publish_latest(fd, {"revision": 2})
        assert m.record(fd, m.LATEST)["revision"] == 2
        assert not temp.exists()
        outside = tmp_path / "untouched"
        outside.write_text("keep")
        temp.symlink_to(outside)
        with pytest.raises(p.PolicyError, match="P5_PUBLICATION_UNCERTAIN"):
            m.publish_latest(fd, {"revision": 3})
        assert outside.read_text() == "keep"
        assert m.record(fd, m.LATEST)["revision"] == 2


def test_bounded_synthetic_ledger_instrumentation():
    # This is a measurement fixture, not a passing performance assertion.
    # Later qualification records actual wall/CPU/RSS and state bytes.
    tracemalloc.start()
    wall, cpu = time.monotonic(), time.process_time()
    ledger = None
    invocations = 0
    for start in range(0, 1800, 30):
        ledger = merge(ledger, [decision(i, size=4096) for i in range(start, start + 30)],
                       run=f"{invocations + 1:032x}")
        invocations += 1
        if ledger["capacity_exhausted"]:
            break
    project_started = time.monotonic()
    report = projection(ledger)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print({"wall_seconds": time.monotonic() - wall, "cpu_seconds": time.process_time() - cpu,
           "cached_projection_seconds": time.monotonic() - project_started,
           "python_peak_bytes": peak, "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           "serialized_state_bytes": len(p.canonical(ledger)), "invocations": invocations,
           "retained_records": len(list(a.records(ledger))), "coverage": report["coverage"]})
    assert len(p.canonical(ledger)) <= a.MAX_BYTES
    assert len(list(a.records(ledger))) <= a.MAX_RECORDS
    assert report["complete"] is False


@pytest.mark.parametrize("count", [255, 256, 257, 544])
def test_ext4_lexical_fallback_converges_after_cookie_ambiguity(tmp_path, monkeypatch, count):
    """Fault model: a stable ext4 namespace cannot resume native cookies."""
    parent = tmp_path / inv.NAMESPACES[NS][0]
    parent.mkdir(parents=True)
    for i in range(count):
        (parent / f"{i:032x}").mkdir()
    monkeypatch.setattr(page, "mount_details", lambda fd: {
        "filesystem": "ext4", "mount_identity": "a" * 64})
    def ambiguous(*args, **kwargs):
        raise p.PolicyError("P5_DIRECTORY_COOKIE_AMBIGUOUS")
    monkeypatch.setattr(page, "_kernel_entries", ambiguous)
    state = None
    observed = []
    with absolute_dir(tmp_path) as repo:
        for _ in range((count + 31) // 32 + 1):
            rows, state, end, eof, note = page.batch(repo, NS, state, None, AT, AGE, 32, deadline())
            assert note is None and state["kind"] == "lexical"
            assert len(rows) <= 32
            observed.extend(relative for _, relative in rows)
            assert page.finalize(repo, NS, state, end, eof, deadline())
            if eof:
                break
        assert state["exhausted"]
        expected = [inv.NAMESPACES[NS][0] + f"/{i:032x}/owner.json" for i in range(count)]
        assert observed == expected


def test_lexical_interrupted_page_replays_only_unprocessed_members(tmp_path, monkeypatch):
    parent = tmp_path / inv.NAMESPACES[NS][0]
    parent.mkdir(parents=True)
    for i in range(40):
        (parent / f"{i:032x}").mkdir()
    monkeypatch.setattr(page, "mount_details", lambda fd: {
        "filesystem": "ext4", "mount_identity": "a" * 64})
    def ambiguous(*args, **kwargs):
        raise p.PolicyError("P5_DIRECTORY_COOKIE_AMBIGUOUS")
    monkeypatch.setattr(page, "_kernel_entries", ambiguous)
    with absolute_dir(tmp_path) as repo:
        rows, state, end, eof, note = page.batch(repo, NS, None, None, AT, AGE, 32, deadline())
        assert note is None and not eof
        assert page.finalize(repo, NS, state, rows[2][0], False, deadline())
        resumed, resumed_state, _, _, note = page.batch(repo, NS, state, None, AT, AGE, 32, deadline())
        assert note is None and resumed[0] == rows[3]
        assert resumed_state["generation"] == state["generation"]
        (parent / ("f" * 32)).mkdir()
        assert not page.finalize(repo, NS, resumed_state, resumed[-1][0], False, deadline())
        _, revised, _, _, note = page.batch(repo, NS, state, None, LATER, AGE, 32, deadline())
        assert note is None and revised["generation"] != state["generation"]


def test_ext4_lexical_fallback_cap_is_explicit(tmp_path, monkeypatch):
    parent = tmp_path / inv.NAMESPACES[NS][0]
    parent.mkdir(parents=True)
    for i in range(9):
        (parent / f"{i:032x}").mkdir()
    monkeypatch.setattr(page, "mount_details", lambda fd: {
        "filesystem": "ext4", "mount_identity": "a" * 64})
    monkeypatch.setattr(page, "MAX_LEXICAL_ENUM", 8)
    def ambiguous(*args, **kwargs):
        raise p.PolicyError("P5_DIRECTORY_COOKIE_AMBIGUOUS")
    monkeypatch.setattr(page, "_kernel_entries", ambiguous)
    with absolute_dir(tmp_path) as repo:
        rows, state, end, eof, note = page.batch(repo, NS, None, None, AT, AGE, 2, deadline())
        assert (rows, state, end, eof, note) == ([], None, None, False, "P5_ENUMERATION_INCOMPLETE")


def test_ext4_exhaustion_rejects_skipped_native_member(tmp_path, monkeypatch):
    """Opaque offsets cannot assert completion without durable membership."""
    parent = tmp_path / inv.NAMESPACES[NS][0]
    parent.mkdir(parents=True)
    for name in ("a" * 32, "b" * 32):
        (parent / name).mkdir()
    monkeypatch.setattr(page, "mount_details", lambda fd: {
        "filesystem": "ext4", "mount_identity": "a" * 64})
    with absolute_dir(tmp_path) as repo:
        state = {"kind": "cookie", "exhausted": True,
                 "stamp": page.scope_stamp(repo, NS)}
        observed = {inv.NAMESPACES[NS][0] + "/" + "a" * 32 + "/owner.json"}
        with pytest.raises(p.PolicyError, match="P5_DIRECTORY_MEMBERSHIP_UNVERIFIED"):
            page.verify_exhaustion(repo, NS, state, observed.__contains__, deadline())
        assert not state.get("membership_verified")
        observed.add(inv.NAMESPACES[NS][0] + "/" + "b" * 32 + "/owner.json")
        page.verify_exhaustion(repo, NS, state, observed.__contains__, deadline())
        assert state["membership_verified"]
