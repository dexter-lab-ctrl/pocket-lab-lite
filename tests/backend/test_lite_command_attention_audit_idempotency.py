from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from pocket_lab_test_utils import ensure_runtime_path, prepare_sqlite_test_database


def _configure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ensure_runtime_path()
    target = tmp_path / "state" / "pocketlab-lite.sqlite3"
    prepare_sqlite_test_database(target, monkeypatch)
    from api_fastapi.db.migrations import apply_migrations, current_schema_version, latest_schema_version

    apply_migrations()
    assert current_schema_version() == latest_schema_version()
    return target


def test_acknowledgement_reuses_existing_audit_evidence_without_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database = _configure(tmp_path, monkeypatch)
    from api_fastapi.services.lite_control_plane_store import ControlPlaneProjectionStore

    conn = sqlite3.connect(database)
    try:
        conn.execute(
            """
            INSERT INTO command_lifecycle(
                command_id,entity_type,entity_id,operation_type,status,
                created_at,updated_at,updated_at_epoch_ms,source_ref,summary,
                metadata_json,lifecycle_stage,terminal_at,attention_status,
                attention_updated_at,attention_updated_at_epoch_ms
            ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                "reopened-attention", "device", "device-missing",
                "agent.restart", "undeliverable",
                "2026-07-01T00:00:00Z", "2026-07-01T00:00:00Z",
                1782864000000, "test", "undeliverable", "{}", "failed",
                "2026-07-01T00:00:00Z", "active",
                "2026-07-01T00:00:00Z", 1782864000000,
            ),
        )
        conn.execute(
            """
            INSERT INTO audit_evidence_index(
                event_type,entity_type,entity_id,operation_id,status,evidence_ref,
                created_at,created_at_epoch_ms,summary
            ) VALUES(?,?,?,?,?,?,?,?,?)
            """,
            (
                "command.attention_acknowledged", "device", "device-missing",
                "reopened-attention", "undeliverable", "command-attention",
                "2026-07-01T00:01:00Z", 1782864060000,
                "Command attention acknowledged.",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    store = ControlPlaneProjectionStore()
    commands_before = store.domain_revision("commands")
    audit_before = store.domain_revision("audit")

    assert store.acknowledge_command_attention("reopened-attention") is True
    assert store.acknowledge_command_attention("reopened-attention") is False

    conn = sqlite3.connect(database)
    try:
        state = conn.execute(
            "SELECT attention_status FROM command_lifecycle WHERE command_id=?",
            ("reopened-attention",),
        ).fetchone()[0]
        count = conn.execute(
            """
            SELECT COUNT(*) FROM audit_evidence_index
            WHERE event_type='command.attention_acknowledged'
              AND operation_id='reopened-attention'
              AND evidence_ref='command-attention'
            """
        ).fetchone()[0]
    finally:
        conn.close()

    assert state == "acknowledged"
    assert count == 1
    assert store.domain_revision("commands") == commands_before + 1
    assert store.domain_revision("audit") == audit_before


@pytest.mark.parametrize("seed", (682, 683, 1701))
def test_assurance_event_delivery_state(tmp_path, monkeypatch, seed, record_property):
    """The model is a set of acknowledged IDs. The system under test is the real projection writer."""
    import asyncio
    import sys
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    import json
    import jsonschema

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts/dev/lite"))
    from assurance_invariants import example, sequence
    from assurance_trace import envelope, observe, project
    from assurance_plan import schema

    database = _configure(tmp_path, monkeypatch)
    from api_fastapi.services.lite_control_plane_store import ControlPlaneProjectionStore
    from api_fastapi.services.nats_bus import PocketLabEventBus
    from api_fastapi.services.workflow_engine import WORKFLOW_ENGINE
    delivered = []
    monkeypatch.setattr(WORKFLOW_ENGINE, "enqueue_event", delivered.append)
    bus = PocketLabEventBus()
    store = ControlPlaneProjectionStore()
    contract = json.loads((root / "contracts/schemas/operation-event.schema.json").read_text())
    ids = ("fixture-a", "fixture-b", "fixture-c")
    with sqlite3.connect(database) as conn:
        for key in ids:
            conn.execute("""INSERT INTO command_lifecycle(
                command_id,entity_type,entity_id,operation_type,status,created_at,updated_at,
                updated_at_epoch_ms,source_ref,summary,metadata_json,lifecycle_stage,terminal_at,
                attention_status,attention_updated_at,attention_updated_at_epoch_ms)
                VALUES(?, 'device','fixture','agent.restart','undeliverable','2026-01-01T00:00:00Z',
                '2026-01-01T00:00:00Z',1,'test','fixture','{}','failed','2026-01-01T00:00:00Z',
                'active','2026-01-01T00:00:00Z',1)""", (key,))
    conn.close()
    version = store.domain_revision("commands")
    events = [bus.envelope("pocketlab.events.assurance", "attention", {"command_id": key, "status": "undeliverable"},
                           trace_id="test-" + key) for key in ids]
    seen = set()
    counts = [0] * len(ids)
    steps = sequence(seed, (0, 1, 2), (2, 0, 2, 1))
    with example("INV-02", seed, steps, record_property) as (scope, actions):
        assert not store.acknowledge_command_attention("absent")
        for index in actions:
            key, item = ids[index], events[index]
            counts[index] += 1
            jsonschema.validate(item, contract)
            assert item["id"] == item["event_id"] and item["trace_id"] == item["correlation_id"]
            if key not in seen:
                observe(scope, "command", command_id=key, trace_id=item["trace_id"])
                assert envelope(scope, item)
            bus._record(item)
            msg = SimpleNamespace(metadata=SimpleNamespace(num_delivered=counts[index]), ack_sync=AsyncMock())
            attempt = bus.delivery_attempt(msg)
            observe(scope, "worker", event_id=item["id"], delivery=attempt)
            assert store.acknowledge_command_attention(key) is (key not in seen)
            seen.add(key)
            asyncio.run(bus.ack_message(msg))
            msg.ack_sync.assert_awaited_once_with(timeout=1.0)
            observe(scope, "ack", event_id=item["id"], delivery=attempt)
            revision = store.domain_revision("commands")
            observe(scope, "assertion", "PASS" if revision == version + len(seen) else "FAIL",
                    generation=revision, expected=version + len(seen), observed=revision)
            assert revision == version + len(seen) and len(delivered) == len(seen)
            observe(scope, "journal", event_id=item["id"], operation_id=key, generation=revision)
            observe(scope, "projection", event_id=item["id"], operation_id=key, generation=revision)
        with sqlite3.connect(database) as conn:
            assert conn.execute("SELECT count(*) FROM audit_evidence_index WHERE event_type="
                                "'command.attention_acknowledged'").fetchone()[0] == len(seen)
        conn.close()
        schema(root, "trace", project())
