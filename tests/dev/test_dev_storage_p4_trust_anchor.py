"""Disposable independent-anchor protocol regression fixtures; not operational assurance."""
from pathlib import Path
import json
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import shutil

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
import dev_storage_policy as p
from dev_storage_anchor_service import Ledger, signed_response
from dev_storage_trust_anchor import Client

ROOT = Path(__file__).resolve().parents[2]
AT = "2026-12-06T00:00:00Z"
WORKSPACE = "a" * 64


def test_independent_checkpoint_detects_whole_domain_rollback_and_pending():
    key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    client = Client(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                    lambda request: signed_response(ledger, key, request))
    empty = {"workspace": WORKSPACE, "trust": None, "scopes": {}}
    first = {**empty, "trust": {"generation": 1, "head": "b" * 64}}
    pending = client.prepare(empty, first, scope="trust", generation=0,
                             transition="bootstrap", at=AT, previous_record=None)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_OWNER_REVIEW_REQUIRED"):
        client.current(empty, AT, bootstrap=True)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_OWNER_REVIEW_REQUIRED"):
        client.reconcile(empty, "reconcile-anchor:" + p.digest(pending))
    client.reconcile(first, "reconcile-anchor:" + p.digest(pending))
    assert client.reconcile(first, "reconcile-anchor:" + p.digest(pending)) == p.digest(pending)
    assert client.commit(first, pending) == p.digest(pending)
    assert client.current(first, AT)["state"] == first
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORY_ROLLBACK_OR_CONFLICT"):
        client.current(empty, AT, bootstrap=True)
    scope = "browser-tests:deterministic-completion-summary:archive:p4-small-completion-summary/v1"
    second = {**first, "scopes": {scope: {"generation": 1, "head": "c" * 64, "revoked": False}}}
    candidate = client.prepare(first, second, scope=scope, generation=1,
                               transition="activated", at=AT, previous_record=None)
    client.commit(second, candidate)
    assert client.commit(second, candidate) == p.digest(candidate)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_TRANSITION_REJECTED"):
        client.commit(first, pending)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_OWNER_REVIEW_REQUIRED"):
        client.reconcile(first, "reconcile-anchor:" + p.digest(pending))
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORY_ROLLBACK_OR_CONFLICT"):
        client.current(first, AT)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_CLOCK_REGRESSED"):
        client.current(second, "2026-12-05T23:59:59Z")
    malicious = {**second, "scopes": {}}
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_TRANSITION_REJECTED"):
        client.prepare(second, malicious, scope=scope, generation=2,
                       transition="revoked", at=AT, previous_record="c" * 64)


def test_anchor_response_is_nonce_bound():
    key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    stale = signed_response(ledger, key, {"workspace": WORKSPACE, "nonce": "0" * 64,
                                        "action": "read", "expected": None, "checkpoint": None})
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_RESPONSE_INVALID"):
        Client(public, lambda request: stale).request(WORKSPACE, "read")


def test_real_socket_admits_executor_and_root_read_only_but_not_root_mutation():
    """Exercise SO_PEERCRED with the fixed administrative observation seam."""
    if os.getuid() != 1000:
        pytest.skip("the bounded integration fixture targets executor UID 1000")
    sudo = subprocess.run(["sudo", "-n", "true"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if sudo.returncode != 0:
        pytest.skip("passwordless sudo is required for the disposable UID fixture")

    # Taskfile's bounded scratch environment may use a relative TMPDIR.  The
    # UID-993 helper must receive absolute paths because it cannot traverse the
    # developer's private checkout path.
    root = Path(tempfile.mkdtemp(prefix="pocketlab-c3-integration-", dir="/tmp")).resolve()
    os.chmod(root, 0o755)
    state_dir = root / "state"
    socket_dir = root / "socket"
    client_root = root / "client-root"
    module_dir = root / "modules"
    state_dir.mkdir(mode=0o700)
    socket_dir.mkdir(mode=0o750)
    client_root.mkdir(mode=0o700)
    os.chmod(socket_dir, 0o750)
    module_dir.mkdir(mode=0o755)
    for name in ("dev_storage_anchor_service.py", "dev_storage_policy.py",
                 "dev_storage_fs.py", "dev_storage_observation.py",
                 "dev_storage_trust_anchor.py"):
        shutil.copyfile(ROOT / "scripts/dev/lite" / name, module_dir / name)
        os.chmod(module_dir / name, 0o644)
    (module_dir / "dev_storage_planning.py").write_text(
        "from datetime import datetime, timezone\n"
        "def now_utc():\n"
        "    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')\n",
        encoding="utf-8")
    os.chmod(module_dir / "dev_storage_planning.py", 0o644)
    key = Ed25519PrivateKey.generate()
    key_path = state_dir / "service.key"
    key_path.write_bytes(key.private_bytes_raw())
    os.chmod(key_path, 0o600)
    socket_path = socket_dir / "c3.sock"
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    subprocess.run(["sudo", "-n", "chown", "993:983", str(state_dir)], check=True)
    subprocess.run(["sudo", "-n", "chown", "993:983", str(key_path)], check=True)
    subprocess.run(["sudo", "-n", "chown", f"993:{os.getgid()}", str(socket_dir)], check=True)

    helper = """
from pathlib import Path
import sys
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from dev_storage_anchor_service import open_database, serve
state_dir, workspace, socket_path, key_path = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4])
ledger = open_database(state_dir, workspace, initialize=True)
key = Ed25519PrivateKey.from_private_bytes(key_path.read_bytes())
serve(ledger, key, socket_path, 1000, allow_administrator_read=True)
"""
    process = subprocess.Popen(
        ["sudo", "-n", "-u", "#993", "env", "-i",
             "PATH=/usr/bin:/bin", "PYTHONPATH=" + str(module_dir),
         "PYTHONNOUSERSITE=1", "PYTHONDONTWRITEBYTECODE=1", "/usr/bin/python3",
         "-c", helper, str(state_dir), WORKSPACE, str(socket_path), str(key_path)],
        start_new_session=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 5
        while not socket_path.exists() and time.monotonic() < deadline:
            if process.poll() is not None:
                stderr = process.stderr.read() if process.stderr else ""
                pytest.fail("C3 fixture exited before binding: " + stderr)
            time.sleep(0.02)
        assert socket_path.exists()
        # The fixture models the intended configured-executor group custody;
        # the protected host's existing socket mode is not changed by this test.
        subprocess.run(["sudo", "-n", "chown", f"993:{os.getgid()}",
                         str(socket_path)], check=True)

        from dev_storage_trust_anchor import _socket_exchange
        client = Client(public, lambda request: _socket_exchange(
            client_root, socket_path, request, expected_uid=993))
        try:
            assert client.request(WORKSPACE, "read")["current"] is None
        except p.PolicyError as exc:
            details = subprocess.run(
                ["sudo", "-n", "stat", "-c", "%a %u:%g %F %n", str(socket_dir),
                 str(socket_path)], capture_output=True, text=True, check=False)
            pytest.fail(str(exc) + "\n" + details.stdout + details.stderr)

        root_helper = """
import json
from pathlib import Path
import sys
from dev_storage_trust_anchor import _socket_exchange
root, workspace, socket_path = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
action = sys.argv[4]
request = {"workspace": workspace, "nonce": "a" * 64,
           "action": action, "expected": None, "checkpoint": None}
print(json.dumps(_socket_exchange(root, socket_path, request, expected_uid=993)["body"]))
"""
        def admin_body(action):
            result = subprocess.run(
                ["sudo", "-n", "env", "-i", "PATH=/usr/bin:/bin",
                 "PYTHONPATH=" + str(module_dir),
                 "PYTHONNOUSERSITE=1", "PYTHONDONTWRITEBYTECODE=1",
                 "/usr/bin/python3", "-c", root_helper, str(client_root),
                 WORKSPACE, str(socket_path), action],
                check=True, capture_output=True, text=True,
            )
            return json.loads(result.stdout)

        assert admin_body("read")["status"] == "ok"
        blocked = admin_body("prepare")
        assert blocked["status"] == "blocked"
        assert blocked["reason"] == "P4_ANCHOR_ADMINISTRATIVE_READ_ONLY"

        # Give an otherwise unprivileged fixture caller only transport access;
        # the service must reject it from the SO_PEERCRED admission branch.
        subprocess.run(["sudo", "-n", "chmod", "0755", str(socket_dir)], check=True)
        subprocess.run(["sudo", "-n", "chown", "993:65534", str(socket_path)], check=True)
        unauthorized_helper = root_helper.replace(
            'print(json.dumps(_socket_exchange(root, socket_path, request, expected_uid=993)["body"]))',
            'try:\n'
            '    _socket_exchange(root, socket_path, request, expected_uid=993)\n'
            'except Exception as exc:\n'
            '    if str(exc).startswith("P4_ANCHOR_"):\n'
            '        print("UNAUTHORIZED_CALLER_REJECTED=" + str(exc))\n'
            '        raise SystemExit(0)\n'
            '    raise\n'
            'raise SystemExit("UNAUTHORIZED_CALLER_ACCEPTED")')
        unauthorized = subprocess.run(
            ["sudo", "-n", "-u", "#65534", "env", "-i", "PATH=/usr/bin:/bin",
             "PYTHONPATH=" + str(module_dir), "PYTHONNOUSERSITE=1",
             "PYTHONDONTWRITEBYTECODE=1", "/usr/bin/python3", "-c",
             unauthorized_helper, str(client_root), WORKSPACE, str(socket_path), "read"],
            check=False, capture_output=True, text=True,
        )
        assert unauthorized.returncode == 0, unauthorized.stdout + unauthorized.stderr
        assert "UNAUTHORIZED_CALLER_REJECTED=P4_ANCHOR_" in unauthorized.stdout
    finally:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=3)
        subprocess.run(["sudo", "-n", "rm", "-rf", "--", str(root)], check=True)


def test_migration_requires_independent_review_and_empty_ledger(monkeypatch, tmp_path):
    import dev_storage_anchor_service as service
    monkeypatch.setattr(service, "now_utc", lambda: AT)
    key = Ed25519PrivateKey.generate()
    state_dir = tmp_path / "anchor"
    state_dir.mkdir(mode=0o700)
    ledger = service.open_database(state_dir, WORKSPACE, initialize=True)
    client = Client(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                    lambda request: signed_response(ledger, key, request))
    state = {"workspace": WORKSPACE, "trust": {"generation": 2, "head": "b" * 64}, "scopes": {}}
    history = {"schema_version": "pocketlab-lite.p4-migration-history/v1",
               "workspace": WORKSPACE, "initial_trust_digest": "c" * 64,
               "initial_key_id": "d" * 64, "rotations": [{"sequence": 1,
               "previous": "c" * 64, "old_key_id": "d" * 64, "new_key_id": "e" * 64,
               "at": AT, "digest": "b" * 64}], "scopes": []}
    body = {"schema_version": "pocketlab-lite.p4-anchor-migration-review/v2",
            "workspace": WORKSPACE, "state": state, "state_digest": p.digest(state),
            "history": history, "history_digest": p.digest(history),
            "source_head": "d" * 40, "source_tree": "e" * 40,
            "reviewed_at": AT}
    review = {"body": body, "signature": key.sign(p.canonical(body)).hex()}
    bad = {**review, "signature": "0" * 128}
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_REVIEW_INVALID"):
        ledger.establish_reviewed_checkpoint(bad, key, "migrate-reviewed-anchor:" + p.digest(bad))
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_TRANSITION_REJECTED"):
        client.request(WORKSPACE, "prepare", checkpoint={"transition": "migrated"})
    checkpoint = ledger.establish_reviewed_checkpoint(review, key, "migrate-reviewed-anchor:" + p.digest(review))
    assert p.digest(client.current(state, AT)) == checkpoint
    assert client.current(state, AT)["sequence"] == 2
    assert ledger.db.execute("SELECT count(*) FROM checkpoints").fetchone() == (2,)
    assert ledger.establish_reviewed_checkpoint(review, key, "migrate-reviewed-anchor:" + p.digest(review)) == checkpoint
    other_body = {**body, "history_digest": "f" * 64}
    other = {"body": other_body, "signature": key.sign(p.canonical(other_body)).hex()}
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_NONEMPTY"):
        ledger.establish_reviewed_checkpoint(other, key, "migrate-reviewed-anchor:" + p.digest(other))
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORY_ROLLBACK_OR_CONFLICT"):
        client.current({**state, "trust": {"generation": 1, "head": "a" * 64}}, AT)
    scope = "browser-tests:deterministic-completion-summary:archive:p4-small-completion-summary/v1"
    active = {**state, "scopes": {scope: {"generation": 1, "head": "f" * 64, "revoked": False}}}
    pending = client.prepare(state, active, scope=scope, generation=1,
                             transition="activated", at=AT, previous_record=None)
    # Actual SQLite persistence, reopen after prepare and after commit. The
    # signed exchange is in process: no separate-UID operational claim.
    ledger.db.close()
    ledger = service.open_database(state_dir, WORKSPACE)
    assert client.request(WORKSPACE, "read")["migration_origin"] == checkpoint
    assert client.reconcile(active, "reconcile-anchor:" + p.digest(pending)) == p.digest(pending)
    ledger.db.close()
    ledger = service.open_database(state_dir, WORKSPACE)
    assert client.reconcile(active, "reconcile-anchor:" + p.digest(pending)) == p.digest(pending)
    assert client.current(active, AT, with_origin=True) == (pending, checkpoint)
    revoked = {**active, "scopes": {scope: {"generation": 2, "head": "1" * 64, "revoked": True}}}
    terminal = client.prepare(active, revoked, scope=scope, generation=2,
                              transition="revoked", at=AT, previous_record="f" * 64)
    client.commit(revoked, terminal)
    assert client.current(revoked, AT, with_origin=True) == (terminal, checkpoint)
    for stale in (state, active):
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORY_ROLLBACK_OR_CONFLICT"):
            client.current(stale, AT)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_NONEMPTY"):
        ledger.establish_reviewed_checkpoint(review, key, "migrate-reviewed-anchor:" + p.digest(review))
    ledger.db.close()


def test_migration_history_rejects_missing_rotation_and_scope():
    from dev_storage_trust_anchor import verify_migration_history
    history = {"schema_version": "pocketlab-lite.p4-migration-history/v1",
               "workspace": WORKSPACE, "initial_trust_digest": "b" * 64,
               "initial_key_id": "c" * 64, "rotations": [], "scopes": []}
    state = {"workspace": WORKSPACE, "trust": {"generation": 1, "head": "b" * 64}, "scopes": {}}
    verify_migration_history(history, state)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_HISTORY_INVALID"):
        verify_migration_history(history, {**state, "trust": {"generation": 2, "head": "d" * 64}})
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_HISTORY_INVALID"):
        verify_migration_history(history, {**state, "scopes": {"scope": {"generation": 1, "head": "e" * 64, "revoked": False}}})


def test_ordered_migration_is_atomic_and_rejects_partial_prefix(monkeypatch):
    import dev_storage_anchor_service as service
    from dev_storage_trust_anchor import migration_steps
    monkeypatch.setattr(service, "now_utc", lambda: AT)
    key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    scope = "browser-tests:archive"
    history = {"schema_version": "pocketlab-lite.p4-migration-history/v1",
               "workspace": WORKSPACE, "initial_trust_digest": "b" * 64,
               "initial_key_id": "c" * 64, "rotations": [],
               "scopes": [{"scope": scope, "events": [
                   {"sequence": 1, "previous": None, "transition": "activated", "at": AT,
                    "digest": "d" * 64, "evidence": {"source_head": "a" * 40,
                    "source_tree": "b" * 40, "key_id": "c" * 64, "digest": "e" * 64,
                    "binding_digest": "f" * 64, "contract_digest": "1" * 64}},
                   {"sequence": 2, "previous": "d" * 64, "transition": "revoked", "at": AT,
                    "digest": "2" * 64, "evidence": None}]}]}
    state = {"workspace": WORKSPACE, "trust": {"generation": 1, "head": "b" * 64},
             "scopes": {scope: {"generation": 2, "head": "2" * 64, "revoked": True}}}
    body = {"schema_version": "pocketlab-lite.p4-anchor-migration-review/v2",
            "workspace": WORKSPACE, "state": state, "state_digest": p.digest(state),
            "history": history, "history_digest": p.digest(history),
            "source_head": "a" * 40, "source_tree": "b" * 40, "reviewed_at": AT}
    review = {"body": body, "signature": key.sign(p.canonical(body)).hex()}
    intent = "migrate-reviewed-anchor:" + p.digest(review)
    steps = migration_steps(review, AT)
    assert [item["transition"] for item in steps] == ["migrated", "activated", "revoked"]
    # Transaction interruption after a prefix row must leave no imported state.
    ledger.db.execute("CREATE TRIGGER interrupt_import BEFORE INSERT ON checkpoints WHEN NEW.sequence=2 BEGIN SELECT RAISE(ABORT, 'interruption'); END")
    with pytest.raises(sqlite3.Error):
        ledger.establish_reviewed_checkpoint(review, key, intent)
    assert ledger.state()[0] is None
    ledger.db.execute("DROP TRIGGER interrupt_import")
    assert ledger.establish_reviewed_checkpoint(review, key, intent) == p.digest(steps[-1])
    assert ledger.establish_reviewed_checkpoint(review, key, intent) == p.digest(steps[-1])
    ledger.db.execute("DELETE FROM checkpoints WHERE sequence=3")
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_PREFIX_INCOMPLETE"):
        ledger.state()


def test_external_commit_response_loss_retries_exact_checkpoint():
    key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    lost = False

    def exchange(request):
        nonlocal lost
        response = signed_response(ledger, key, request)
        if request["action"] == "commit" and not lost:
            lost = True
            raise OSError("response lost after external commit")
        return response

    client = Client(public, exchange)
    empty = {"workspace": WORKSPACE, "trust": None, "scopes": {}}
    first = {**empty, "trust": {"generation": 1, "head": "b" * 64}}
    pending = client.prepare(empty, first, scope="trust", generation=0,
                             transition="bootstrap", at=AT, previous_record=None)
    with pytest.raises(OSError, match="response lost"):
        client.commit(first, pending)
    assert ledger.state()[0] == pending
    assert client.commit(first, pending) == p.digest(pending)


def test_rotation_response_loss_retries_exact_event(monkeypatch):
    import hashlib
    import dev_storage_trust_anchor as anchor
    import dev_storage_anchor_service as service

    service_key = Ed25519PrivateKey.generate()
    old_key = Ed25519PrivateKey.generate()
    new_key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    public = service_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    lost = False
    lose_commit_response = False

    def exchange(request):
        nonlocal lost
        response = signed_response(ledger, service_key, request)
        if lose_commit_response and request["action"] == "commit" and not lost:
            lost = True
            raise OSError("rotation response lost after external commit")
        return response

    client = Client(public, exchange)
    empty = {"workspace": WORKSPACE, "trust": None, "scopes": {}}
    first = {**empty, "trust": {"generation": 1, "head": "b" * 64}}
    bootstrap = client.prepare(empty, first, scope="trust", generation=0,
                               transition="bootstrap", at=AT, previous_record=None)
    client.commit(first, bootstrap)
    later = "2026-12-06T01:00:00Z"
    monkeypatch.setattr(service, "now_utc", lambda: later)
    old_public = old_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    new_public = new_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    body = {"schema_version": "pocketlab-lite.p4-qualifier-rotation/v1",
            "workspace": WORKSPACE, "sequence": 1,
            "previous": "b" * 64,
            "old_key_id": hashlib.sha256(bytes.fromhex(old_public)).hexdigest(),
            "new_key_id": hashlib.sha256(bytes.fromhex(new_public)).hexdigest(),
            "new_key": new_public, "at": later}
    event = {"body": body, "old_signature": old_key.sign(p.canonical(body)).hex(),
             "new_signature": new_key.sign(p.canonical(body)).hex()}
    review_body = {"schema_version": "pocketlab-lite.p4-anchor-rotation-review/v1",
                   "workspace": WORKSPACE, "previous_checkpoint": p.digest(bootstrap),
                   "old_public_key": old_public, "event": event, "reviewed_at": later}
    review = {"body": review_body, "signature": service_key.sign(p.canonical(review_body)).hex()}
    ledger.authorize_rotation(review, service_key,
                              "authorize-reviewed-rotation:" + p.digest(review))
    event_id = p.digest(event)
    next_state = {**first, "trust": {"generation": 2, "head": event_id}}
    candidate = client.prepare(first, next_state, scope="trust", generation=0,
                               transition="rotate", at=later, previous_record=body["previous"])
    lose_commit_response = True
    with pytest.raises(OSError, match="rotation response lost"):
        client.commit(next_state, candidate)
    assert ledger.state()[0] == candidate
    assert client.commit(next_state, candidate) == p.digest(candidate)


def test_local_migration_intent_precedes_import_and_reconciliation(tmp_path, monkeypatch):
    import dev_storage_activation as activation
    import dev_storage_anchor_service as service
    from dev_storage_fs import absolute_dir
    monkeypatch.setattr(service, "now_utc", lambda: AT)
    key = Ed25519PrivateKey.generate()
    ledger = Ledger.initialize(sqlite3.connect(":memory:"), WORKSPACE)
    client = Client(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex(),
                    lambda request: signed_response(ledger, key, request))
    state = {"workspace": WORKSPACE, "trust": {"generation": 1, "head": "b" * 64}, "scopes": {}}
    history = {"schema_version": "pocketlab-lite.p4-migration-history/v1",
               "workspace": WORKSPACE, "initial_trust_digest": "b" * 64,
               "initial_key_id": "c" * 64, "rotations": [], "scopes": []}
    body = {"schema_version": "pocketlab-lite.p4-anchor-migration-review/v2",
            "workspace": WORKSPACE, "state": state, "state_digest": p.digest(state),
            "history": history, "history_digest": p.digest(history),
            "source_head": "d" * 40, "source_tree": "e" * 40, "reviewed_at": AT}
    review = {"body": body, "signature": key.sign(p.canonical(body)).hex()}
    monkeypatch.setattr(activation.anchor, "client_for", lambda root: client)
    monkeypatch.setattr(activation, "historical_manifest", lambda store, root: (state, history))
    monkeypatch.setattr(activation, "_anchor_state", lambda store, root: state)
    monkeypatch.setattr(activation.case_evidence, "source_identity", lambda root: ("d" * 40, "e" * 40))
    class LocalStore:
        def __init__(self, fd):
            self.domain = fd
        def require_clear(self):
            pass
        def seal(self, body):
            return {"body": body}
        def unseal(self, value):
            return value["body"]
    with absolute_dir(tmp_path) as fd:
        store = LocalStore(fd)
        intent = "record-migration-intent:" + p.digest(review)
        invalid = {**review, "signature": "0" * 128}
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_REVIEW_INVALID"):
            activation.record_migration_intent(store, tmp_path, invalid,
                "record-migration-intent:" + p.digest(invalid), AT)
        first = activation.record_migration_intent(store, tmp_path, review, intent, AT)
        assert activation.record_migration_intent(store, tmp_path, review, intent, AT) == first
        assert ledger.state()[0] is None
    # Reopen the private local directory before the external administrator
    # imports anything. This proves the local intent survives process/domain
    # reopen; it remains development durability evidence, not independent
    # operational assurance.
    with absolute_dir(tmp_path) as fd:
        store = LocalStore(fd)
        expected_intent = activation._migration_intent_body(review, client.key, [])
        assert store.unseal(activation.record(fd, activation.MIGRATION_INTENT)) == expected_intent
        assert activation.anchor_status(store, tmp_path)["state"] == "owner_review_required"
        checkpoint = ledger.establish_reviewed_checkpoint(review, key, "migrate-reviewed-anchor:" + p.digest(review))
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_RECONCILIATION_REQUIRED"):
            activation._current_anchor(store, tmp_path, AT)
        assert activation.record_migration_intent(store, tmp_path, review, intent, AT) == first
        reconciled = activation.reconcile_anchor(store, tmp_path, "reconcile-anchor:" + checkpoint)
        assert activation.reconcile_anchor(store, tmp_path, "reconcile-anchor:" + checkpoint) == reconciled
        assert p.digest(activation._current_anchor(store, tmp_path, AT)) == checkpoint
        assert client.request(WORKSPACE, "read")["migration_origin"] == checkpoint
        # A terminal receipt cannot stand alone after its bound intent is lost.
        import os
        os.unlink(activation.MIGRATION_INTENT, dir_fd=fd)
        with pytest.raises(p.PolicyError, match="P4_ANCHOR_MIGRATION_INTENT_REQUIRED"):
            activation._current_anchor(store, tmp_path, AT)

def test_historical_association_is_exact_and_signed(monkeypatch, tmp_path):
    import hashlib
    import dev_storage_activation as activation
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    binding = {"repository": "dexter-lab-ctrl/pocket-lab-lite", "workspace": WORKSPACE,
               "producer_id": "browser-tests", "artifact_class": "deterministic-completion-summary",
               "capabilities": ["archive", "recover"], "profile_id": "p4-small-completion-summary/v1",
               "profile_digest": "a" * 64, "integration_digest": "b" * 64,
               "policy_digest": p.digest({}), "registry_digest": p.digest({}), "contract_digest": "c" * 64}
    bundle = {"receipts": []}  # digest-binding unit fixture, not qualification
    body = {"schema_version": activation.case_evidence.VERSION, "binding": binding,
            "source_head": "a" * 40, "source_tree": "b" * 40,
            "key_id": "d" * 64, "manifest_digest": "e" * 64,
            "scenarios": [{"evidence_digest": "f" * 64} for _ in range(13)]}
    evidence = {"body": body, "signature": "0" * 128}
    event = {"evidence": evidence, "at": AT}
    scope = "browser-tests:deterministic-completion-summary:archive:p4-small-completion-summary/v1"
    row = {"schema_version": "pocketlab-lite.p4-historical-source-association/v1",
           "event_digest": p.digest(event), "evidence_digest": p.digest(evidence),
           "scope": scope, "binding": binding, "qualifier_key_id": body["key_id"],
           "event_at": AT, "manifest_digest": body["manifest_digest"],
           "scenario_evidence_digests": ["f" * 64] * 13,
           "source_head": "a" * 40, "source_tree": "b" * 40,
           "supporting_evidence_digests": [p.digest(bundle)],
           "review_key_id": hashlib.sha256(bytes.fromhex(public)).hexdigest(),
           "reviewed_at": AT, "disposition": "historical-source-associated",
           "execution_authorization": False}
    sign = lambda value: {"body": value, "signature": key.sign(p.canonical(value)).hex()}
    monkeypatch.setattr(activation.case_evidence, "validate_historical_schema", lambda *args: None)
    monkeypatch.setattr(activation.case_evidence, "historical_contract", lambda *args: {})
    monkeypatch.setattr(activation.case_evidence, "historical_schema_digest", lambda *args: "c" * 64)
    monkeypatch.setattr(activation.case_evidence, "historical_implementation_binding",
                        lambda *args: {"integration_digest": "b" * 64, "profile_digest": "a" * 64})
    assert activation._historical_association(tmp_path, event, scope, sign(row), public,
                                              supporting_bundle=bundle)["source_head"] == "a" * 40
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORICAL_SUPPORTING_EVIDENCE_CHANGED"):
        activation._historical_association(tmp_path, event, scope, sign(row), public)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORICAL_SUPPORTING_EVIDENCE_CHANGED"):
        activation._historical_association(tmp_path, event, scope, sign(row), public,
                                           supporting_bundle={"receipts": [{}]})
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORICAL_ASSOCIATION_CHANGED"):
        activation._historical_association(tmp_path, event, scope, sign({**row, "event_digest": "0" * 64}), public)
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORICAL_ASSOCIATION_SIGNATURE_INVALID"):
        activation._historical_association(tmp_path, event, scope,
            {"body": row, "signature": "0" * 128}, public)
    with pytest.raises(p.PolicyError, match="SCHEMA_INVALID"):
        activation._historical_association(tmp_path, event, scope, sign({**row, "supporting_evidence_digests": []}), public)
    monkeypatch.setattr(activation.case_evidence, "historical_implementation_binding",
                        lambda *args: {"integration_digest": "0" * 64})
    with pytest.raises(p.PolicyError, match="P4_ANCHOR_HISTORICAL_IMPLEMENTATION_CHANGED"):
        activation._historical_association(tmp_path, event, scope, sign(row), public)
