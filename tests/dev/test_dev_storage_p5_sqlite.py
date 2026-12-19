"""R01 SQLite source qualification fixtures; never use an operational workspace."""
from contextlib import contextmanager
import os
from pathlib import Path
import resource
import sys
import time
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_accounting_sqlite as db
import dev_storage_inventory as inv
import dev_storage_maintenance as m
import dev_storage_observation as obs
import dev_storage_pagination as page
import dev_storage_policy as p
from dev_storage_fs import absolute_dir, identity, open_member, parent_dir, relative_dir
from test_dev_storage_p5_accounting import AT, LATER, AGE, BIND, GEN, NS, coverage, decision

OTHER = "docs-summaries"


def deadline():
    return time.monotonic() + 30


def enumeration():
    return {ns: {"version": page.VERSION, "stamp": "a" * 64, "revision": None,
                 "kind": "lexical", "cursor": None, "exhausted": True,
                 "started_at": AT, "observed_at": AT, "generation": GEN}
            for ns in inv.NAMESPACES}


@pytest.fixture
def isolated(tmp_path):
    root, state = tmp_path / "workspace", tmp_path / "private"
    root.mkdir(mode=0o700)
    state.mkdir(mode=0o700)
    return root, state


@contextmanager
def ledger_at(state, *, persist=True):
    with absolute_dir(state) as fd, db.session(fd, persist=persist, deadline=deadline()) as ledger:
        ledger.bind(BIND)
        yield ledger


def fixture_row(root, index, *, namespace=NS, path=None, protection="retain", extra=()):
    row = decision(index, name=namespace, path=path, protection=protection)
    if namespace == OTHER:
        row["producer_id"] = "pocketlab-lite.docs-playwright"
    target = root / row["logical_path"]
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(bytes([index % 251 + 1]) * 4096)
    with absolute_dir(root) as repo, obs.capture(root, deadline()) as trace:
        with parent_dir(repo, row["logical_path"]) as (parent, leaf):
            with open_member(parent, leaf, metadata_only=True) as fd:
                blocks = os.fstat(fd).st_blocks * 512
                inode = p.digest(identity(fd))
        for relative in extra:
            with parent_dir(repo, relative) as (parent, leaf):
                with open_member(parent, leaf, metadata_only=True):
                    pass
    assert trace.complete
    row["measurement"].update(allocated_bytes=blocks, apparent_bytes=target.stat().st_size,
                              allocation_identity=inode)
    return row, {"decision": dict(row), "paths": trace.paths, "complete": True,
                 "allocations": [[inode, blocks, row["logical_path"]]]}


def merge(ledger, states, pairs, run=None):
    rows, namespaces, metadata, proofs = [], {}, {}, {}
    for namespace, row, proof in pairs:
        ident = row["artifact_id"]
        rows.append(row)
        namespaces[ident] = namespace
        metadata[ident] = row["logical_path"].rsplit("/", 1)[0] + "/owner.json"
        proofs[ident] = proof
    ledger.merge(states, rows, namespaces, metadata, run or uuid.uuid4().hex, proofs)


def project(ledger, root, states, scopes=None, at=AT):
    with absolute_dir(root) as repo:
        return ledger.project(repo, states, scopes or coverage(), at, AGE)


def publish(ledger, states, report, *, at=AT):
    policy, registry, digest = m.policy_context()
    result = dict(report)
    total = result.pop("managed_allocated_bytes")
    lower = result.pop("managed_lower_bound")
    run = uuid.uuid4().hex
    summary = {"schema_version": m.RESULT, "run_id": run, "mode": "observe",
               "trigger": "manual", "workspace": "a" * 64, "source": {"head": "b" * 40, "tree": "c" * 40},
               "policy_digest": digest, "config_digest": p.digest(m.load_defaults()),
               "observed_at": at, "freshness": "current", "managed_pressure": m.hysteresis(total, policy["budgets"]),
               "capacity": None, "inventory_complete": False, "managed_observed_bytes": lower,
               "derivative_allocations": None, "accounting": result, "managed_allocated_bytes": total,
               "candidates": [], "counts": {}, "reason_codes": [], "status": "no_work",
               "execution_authorization": False, "operational_trust": False, "qualification_granted": False,
               "effects": [], "operation_ids": [], "receipt_ids": [], "next_action": "review"}
    value = {"schema_version": m.VERSION, "workspace": summary["workspace"], "policy_digest": digest,
             "summary": summary, "cursor": [m.NAMES[0], None], "pressure_memory": None,
             "extended_at": at, "dirty_seen": {}, "plans": [], "last_scheduled_at": None,
             "cursor_revision": None, "enumeration": states, "allocation_ref": ledger.reference(states, run)}
    ledger.publish(value)
    return value


def test_nonempty_cross_invocation_complete_replay_and_cached_read(isolated):
    root, state = isolated
    states = enumeration()
    # Create all stable directories before capturing the first proof.
    first, second = fixture_row(root, 1), fixture_row(root, 2, namespace=OTHER)
    states[OTHER]["exhausted"] = False
    partial = coverage()
    partial[OTHER] = "partial"
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, *first)])
        report = project(ledger, root, states, partial)
        assert not report["complete"]
        assert report["managed_lower_bound"] == first[0]["measurement"]["allocated_bytes"] > 0
        old = publish(ledger, states, report)
    with ledger_at(state) as ledger:
        assert ledger.previous() == old
        states[OTHER]["exhausted"] = True
        merge(ledger, states, [(OTHER, *second)])
        merge(ledger, states, [(OTHER, *second)])
        report = project(ledger, root, states, at=LATER)
        expected = sum(pair[0]["measurement"]["allocated_bytes"] for pair in (first, second))
        assert report["complete"] and report["managed_allocated_bytes"] == expected > 0
        assert report["allocation_identities"] == 2
        latest = publish(ledger, states, report, at=LATER)
    path = state / db.DIRECTORY / db.NAME
    before = path.stat().st_mtime_ns, path.stat().st_size
    with absolute_dir(state) as fd:
        actual, reason, exists = db.read_publication(fd, deadline=deadline())
    assert exists and reason is None and actual == latest
    assert before == (path.stat().st_mtime_ns, path.stat().st_size)


def test_nested_change_reference_change_and_protected_reclassification(isolated):
    root, state = isolated
    hold = root / "hold.json"
    hold.write_text("no active hold")
    row, proof = fixture_row(root, 1, extra=("hold.json",))
    states = enumeration()
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, row, proof)])
        publish(ledger, states, project(ledger, root, states))
    with ledger_at(state) as ledger:
        hold.write_text("active hold")
        report = project(ledger, root, states, at=LATER)
        assert report["managed_allocated_bytes"] is None and report["managed_lower_bound"] is None
        assert report["namespace_states"][NS] == "invalidated"
        assert ledger.pending(10)
        held, exact = fixture_row(root, 1, protection="protected", extra=("hold.json",))
        merge(ledger, states, [(NS, held, exact)])
        report = project(ledger, root, states, at=LATER)
        assert report["complete"] and report["managed_allocated_bytes"] == 0
        assert report["verified_protected_lower_bound"] == held["measurement"]["allocated_bytes"]
        publish(ledger, states, report, at=LATER)
    with ledger_at(state) as ledger:
        (root / row["logical_path"]).write_bytes(b"x" * 8192)
        report = project(ledger, root, states, at=LATER)
        assert not report["complete"] and report["verified_protected_lower_bound"] is None


def test_descendant_alias_conflict_and_stat_mismatch(isolated):
    root, state = isolated
    first, proof = fixture_row(root, 1)
    alias = root / inv.NAMESPACES[OTHER][0] / ("2" * 32) / "summary.json"
    alias.parent.mkdir(parents=True)
    alias.hardlink_to(root / first["logical_path"])
    first, proof = fixture_row(root, 1)
    second, proof2 = fixture_row(root, 2, namespace=OTHER, path=str(alias.relative_to(root)))
    states = enumeration()
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, first, proof), (OTHER, second, proof2)])
        report = project(ledger, root, states)
        assert report["excluded_records"] == 2
        assert not report["complete"] and report["managed_lower_bound"] is None


def test_rollback_binding_reset_and_capacity_savepoint(isolated, monkeypatch):
    root, state = isolated
    states = enumeration()
    first, second = fixture_row(root, 1), fixture_row(root, 2)
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, *first)])
        previous = publish(ledger, states, project(ledger, root, states))
    with pytest.raises(RuntimeError):
        with ledger_at(state) as ledger:
            merge(ledger, states, [(NS, *second)])
            raise RuntimeError("fixture interruption before commit")
    with ledger_at(state) as ledger:
        assert ledger.previous() == previous
        monkeypatch.setattr(db, "MAX_RECORDS", 1)
        with pytest.raises(db.LedgerCapacity):
            merge(ledger, states, [(NS, *second)])
        assert project(ledger, root, states)["allocation_identities"] == 1
        ledger.bind("e" * 64)
        assert not ledger.reused and ledger.generation != previous["allocation_ref"]["generation"]
        assert project(ledger, root, states)["managed_allocated_bytes"] == 0


def test_corruption_quarantine_and_read_only_preview(isolated):
    root, state = isolated
    with ledger_at(state, persist=False) as ledger:
        assert not list(state.iterdir())
        assert project(ledger, root, enumeration())["complete"]
    private = state / db.DIRECTORY
    private.mkdir(mode=0o700)
    damaged = private / db.NAME
    damaged.write_bytes(b"not a database")
    damaged.chmod(0o600)
    with absolute_dir(state) as fd:
        value, reason, exists = db.read_publication(fd, deadline=deadline())
        assert value is None and exists and reason == "P5_ACCOUNTING_LEDGER_UNAVAILABLE"
    assert damaged.read_bytes() == b"not a database"
    with ledger_at(state) as ledger:
        assert ledger.recovered
        states = enumeration()
        publish(ledger, states, project(ledger, root, states))
    assert (private / db.INVALID).read_bytes() == b"not a database"
    assert damaged.is_file()


def test_unsafe_ledger_link_never_opened_or_removed(isolated):
    root, state = isolated
    private = state / db.DIRECTORY
    private.mkdir(mode=0o700)
    outside = root / "protected"
    outside.write_bytes(b"preserve")
    (private / db.NAME).symlink_to(outside)
    with absolute_dir(state) as fd:
        assert db.read_publication(fd, deadline=deadline())[0] is None
    with pytest.raises(p.PolicyError, match="P5_ACCOUNTING_STORAGE_UNSAFE"):
        with ledger_at(state):
            pass
    assert outside.read_bytes() == b"preserve"
    assert (private / db.NAME).is_symlink()


def test_oversized_multiple_namespaces_persistent_completion(isolated):
    """Native WSL2 qualification: two stable scopes above the old 256 cap.

    Ownership/classification is explicitly synthetic. Native pagination,
    descriptor proofs, transactions and disjoint byte reduction are real.
    """
    root, state = isolated
    count = inv.MAX_ENUM + 16
    for namespace in (NS, OTHER):
        for index in range(count):
            target = root / inv.NAMESPACES[namespace][0] / f"{index:032x}" / "summary.json"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"z" * 4096)
    with absolute_dir(root) as repo, relative_dir(repo, inv.NAMESPACES[NS][0]) as fd:
        if page.mount_details(fd)["filesystem"] != "ext4":
            pytest.skip("WSL2 ext4 native-cookie qualification")
    start, cpu = time.monotonic(), time.process_time()
    states = enumeration()
    for namespace in (NS, OTHER):
        states.pop(namespace)
    expected = sum(path.stat().st_blocks * 512 for namespace in (NS, OTHER)
                   for path in (root / inv.NAMESPACES[namespace][0]).glob("*/summary.json"))
    scopes = coverage()
    scopes[NS] = scopes[OTHER] = "partial"
    invocations = 0
    with absolute_dir(root) as repo:
        for namespace in (NS, OTHER):
            for _ in range(count + 2):
                rows, cursor, end, eof, note = page.batch(repo, namespace, states.get(namespace),
                    None, AT, AGE, 10, deadline())
                assert note is None
                if not page.finalize(repo, namespace, cursor, end, eof, deadline()):
                    assert cursor.pop("_restart", False)
                    states[namespace] = cursor
                    scopes[namespace] = "partial"
                    continue
                states[namespace] = cursor
                scopes[namespace] = "enumerated" if eof else "partial"
                pairs = []
                for _, metadata in rows:
                    index = int(Path(metadata).parent.name, 16)
                    pairs.append((namespace, *fixture_row(root, index, namespace=namespace)))
                with ledger_at(state) as ledger:
                    merge(ledger, states, pairs)
                    report = project(ledger, root, states, scopes)
                    assert report["complete"] == all(value == "enumerated" for value in scopes.values())
                    publish(ledger, states, report)
                invocations += 1
                if eof:
                    break
            assert states[namespace]["exhausted"]
    assert report["complete"] and report["managed_allocated_bytes"] == expected > 0
    assert report["allocation_identities"] == 2 * count
    io = {}
    if Path("/proc/self/io").is_file():
        io = {key: int(value) for line in Path("/proc/self/io").read_text().splitlines()
              for key, value in [line.split(":")] if key in {"read_bytes", "write_bytes", "rchar", "wchar"}}
    print({"wall_seconds": time.monotonic() - start, "cpu_seconds": time.process_time() - cpu,
           "rss_peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
           "process_io": io, "database_bytes": (state / db.DIRECTORY / db.NAME).stat().st_size,
           "invocations": invocations, "verified_records": report["verified_records"],
           "proof_members_checked": report["proof_members_checked"], "managed_bytes": expected})


def test_process_exit_rolls_back_unpublished_page(isolated):
    """A disposable child exits with an open, uncommitted transaction."""
    root, state = isolated
    states = enumeration()
    first, second = fixture_row(root, 1), fixture_row(root, 2)
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, *first)])
        previous = publish(ledger, states, project(ledger, root, states))
    pid = os.fork()
    if pid == 0:
        try:
            with ledger_at(state) as ledger:
                merge(ledger, states, [(NS, *second)])
                os._exit(0)
        except BaseException:
            os._exit(1)
    _, status = os.waitpid(pid, 0)
    assert os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0
    with ledger_at(state) as ledger:
        assert ledger.previous() == previous
        assert project(ledger, root, states)["allocation_identities"] == 1
        assert (root / second[0]["logical_path"]).is_file()


def test_current_generation_missing_metadata_retains_existing_payload(isolated, monkeypatch):
    """An unchanged outer directory stamp is not proof of nested membership."""
    root, state = isolated
    states = enumeration()
    row, proof = fixture_row(root, 1)
    payload = root / row["logical_path"]
    metadata = payload.parent / "owner.json"
    metadata.write_text("fixture metadata")
    # Capture after the directory membership is stable.
    row, proof = fixture_row(root, 1, extra=(str(metadata.relative_to(root)),))
    policy, registry, _ = m.policy_context()
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, row, proof)])
        publish(ledger, states, project(ledger, root, states))
    metadata.unlink()
    with ledger_at(state) as ledger:
        report = project(ledger, root, states, at=LATER)
        assert not report["complete"] and report["managed_lower_bound"] is None
        ledger.reconcile_absent(states, coverage(), root, policy, registry, 10)
        assert len(list(ledger._rows())) == 1
        assert payload.is_file()
        publish(ledger, states, project(ledger, root, states, at=LATER))
    payload.unlink()
    with ledger_at(state) as ledger:
        ledger.reconcile_absent(states, coverage(), root, policy, registry, 10)
        assert list(ledger._rows()) == []
        assert not metadata.exists()


def test_reused_logical_path_different_physical_stamp_is_unresolved(isolated):
    root, state = isolated
    states = enumeration()
    first, proof = fixture_row(root, 1)
    payload = root / first["logical_path"]
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, first, proof)])
        publish(ledger, states, project(ledger, root, states))
    # Change physical allocation evidence at the same logical path.
    # No assumption about whether the kernel reused an inode.
    payload.write_bytes(b"replacement" * 8192)
    second, proof2 = fixture_row(root, 2, path=first["logical_path"])
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, second, proof2)])
        report = project(ledger, root, states, at=LATER)
        assert len(list(ledger._rows())) == 2
        assert not report["complete"] and report["managed_lower_bound"] is None
        assert report["excluded_records"] == 2


def test_reconciliation_keyset_wraps_past_unresolved_rows(isolated):
    root, state = isolated
    states = enumeration()
    pairs = [fixture_row(root, index) for index in range(1, 5)]
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, *pair) for pair in pairs])
        revised = {**states, NS: {**states[NS], "generation": "d" * 32}}
        observed = []
        for _ in range(5):
            selected = ledger._reconciliation_page(revised, coverage(), 1)
            assert len(selected) == 1
            ns, key, *_ = selected[0]
            observed.append((ns, key))
            ledger.db.execute("UPDATE ledger_generation SET reconcile_after=? WHERE id=1",
                              (ns + ":" + key,))
        assert len(set(observed[:4])) == 4
        assert observed[4] == observed[0]


def test_bounded_probe_cache_reopens_evicted_allocations(isolated, monkeypatch):
    root, state = isolated
    states = enumeration()
    monkeypatch.setattr(db, "MAX_PROBE_CACHE", 1)
    pairs = [fixture_row(root, i) for i in range(1, 5)]
    # Capture final directory stamps only after the fixture is stable.
    pairs = [fixture_row(root, i) for i in range(1, 5)]
    expected = sum((root / pair[0]["logical_path"]).stat().st_blocks * 512 for pair in pairs)
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, *pair) for pair in pairs])
        report = project(ledger, root, states)
        assert report["complete"]
        assert report["managed_allocated_bytes"] == expected
        assert report["rows_inserted"] == 4
        assert report["proof_members_checked"] > 0
        assert report["proof_records_deferred"] == 0


def test_proof_order_wraps_without_promoting_previous_evidence(isolated):
    root, state = isolated
    states = enumeration()
    pairs = [fixture_row(root, i) for i in range(1, 5)]
    pairs = [fixture_row(root, i) for i in range(1, 5)]
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, *pair) for pair in pairs])
        ordered = [(ns, key) for ns, key, *_ in ledger._rows()]
        after = ":".join(ordered[1])
        assert [(ns, key) for ns, key, *_ in ledger._proof_order(after)] == ordered[2:] + ordered[:2]
        publish(ledger, states, project(ledger, root, states))
    (root / pairs[0][0]["logical_path"]).write_bytes(b"changed")
    with ledger_at(state) as ledger, absolute_dir(root) as repo:
        report = ledger.project(repo, states, coverage(), LATER, AGE, after=after)
        assert not report["complete"]
        assert report["managed_allocated_bytes"] is None
        assert report["unresolved_records"] >= 1


def test_r01_sqlite_reader_cannot_see_uncommitted_publication(isolated):
    """Real separate process reads previous committed publication or defers."""
    import multiprocessing
    root, state = isolated
    first = fixture_row(root, 1)
    second = fixture_row(root, 2)
    states = enumeration()
    with ledger_at(state) as ledger:
        merge(ledger, states, [(NS, *first)])
        old = publish(ledger, states, project(ledger, root, states))
    ctx = multiprocessing.get_context("fork")
    ready, release = ctx.Event(), ctx.Event()
    def writer():
        with ledger_at(state) as ledger:
            merge(ledger, states, [(NS, *second)])
            ready.set()
            if not release.wait(10):
                raise RuntimeError("fixture barrier timed out")
            # No publication: rollback when the session exits.
    child = ctx.Process(target=writer)
    child.start()
    try:
        assert ready.wait(10)
        with absolute_dir(state) as fd:
            actual, reason, exists = db.read_publication(fd, deadline=deadline())
        assert exists and (actual == old or actual is None and reason is not None)
    finally:
        release.set()
        child.join(10)
        if child.is_alive():
            child.terminate()
            child.join(5)
    assert child.exitcode == 0
    with ledger_at(state) as ledger:
        assert ledger.previous() == old
        assert project(ledger, root, states)["allocation_identities"] == 1


def test_r01_proof_reader_parity_and_unsafe_members(isolated):
    """Native openat2 when available; otherwise the existing descriptor walk."""
    root, _ = isolated
    directory = root / "payload"
    directory.mkdir()
    leaf = directory / "file"
    leaf.write_bytes(b"r01")
    (root / "alias").symlink_to(directory, target_is_directory=True)
    os.mkfifo(root / "fifo")
    with absolute_dir(root) as fd:
        reader = obs.ProofReader(fd)
        for relative in ("payload", "payload/file"):
            assert reader.probe(relative) == obs.probe_evidence(fd, relative)
            assert reader.probe(relative) is not None
        assert reader.probe("alias/file") is None
        assert reader.probe("fifo") is None
        assert reader.probe("../outside") is None
        old = reader.probe("payload/file")
        leaf.write_bytes(b"changed")
        assert reader.probe("payload/file") != old


def test_r01_openat2_never_falls_back_on_mount_rejection(isolated, monkeypatch):
    import errno
    root, _ = isolated
    with absolute_dir(root) as fd:
        reader = obs.ProofReader(fd)
        # Deterministic fault model, not a claim that a mount was created.
        reader.backend = "openat2"
        def reject(relative):
            raise OSError(errno.EXDEV, "fixture cross mount")
        monkeypatch.setattr(reader, "_open", reject)
        def forbidden(*args):
            pytest.fail("unsafe openat2 path retried using fallback")
        monkeypatch.setattr(obs, "probe_evidence", forbidden)
        assert reader.probe("payload") is None


def test_r01_reviewed_package_requires_current_external_observation(isolated):
    # Synthetic ledger proof: no package review or qualification is minted.
    root, state = isolated
    namespace = "developer-packages"
    path = inv.NAMESPACES[namespace][0] + "/00000000000000000000000000000001/developer-source.tar.gz"
    row, proof = fixture_row(root, 1, namespace=namespace, path=path)
    row["producer_id"] = proof["decision"]["producer_id"] = "source-packaging"
    states = enumeration()
    run = uuid.uuid4().hex
    expected = (root / path).stat().st_blocks * 512
    with ledger_at(state) as ledger, absolute_dir(root) as repo:
        merge(ledger, states, [(namespace, row, proof)], run=run)
        current = ledger.project(repo, states, coverage(), AT, AGE, current_run_id=run)
        assert current["complete"] and current["managed_allocated_bytes"] == expected
        stale = ledger.project(repo, states, coverage(), LATER, AGE, current_run_id=uuid.uuid4().hex)
        assert not stale["complete"]
        assert stale["managed_lower_bound"] is None and stale["managed_allocated_bytes"] is None
        assert ledger.pending(10)
