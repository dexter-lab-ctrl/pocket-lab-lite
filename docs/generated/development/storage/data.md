---
title: "SQLite, journals and evidence"
description: "R01 owns accounting proofs. Watch owns a derived alert store. Insights uses separate bounded JSON. Neither derived store can settle a reservation or replace a receipt."
generated: true
audience: development
page_type: reference
confidence: source-derived
generator: scripts/docs/storage/generate.py
schema_revision: 1
source_fingerprint: 7bbb1f33cd08a48dd2d9a33d6c4fe7526423c0f97dc2ff80874bfb000ada850f
validation_status: generated
---

# SQLite, journals and evidence

[Development Storage Framework](../../../development/storage/index.md) · [Assurance](evidence.md) · [Command index](everyday.md)

R01 owns accounting proofs. Watch owns a derived alert store. Insights uses separate bounded JSON. Neither derived store can settle a reservation or replace a receipt.

## Watch outbox and delivery {#view-delivery}

An acknowledgement belongs to one occurrence. Recovery and recurrence are transitions. Adapter acceptance cannot prove a visible banner.

```mermaid
flowchart TD
    accTitle: Watch outbox and delivery
    accDescr: An acknowledgement belongs to one occurrence. Recovery and recurrence are transitions. Adapter acceptance cannot prove a visible banner.
    CommittedObserve -->|"evaluate change"| Transition
    Transition -->|"atomic event and outbox"| SQLite
    SQLite -->|"acknowledge locally"| Acknowledged
    Acknowledged -->|"recovery or recurrence"| Transition
    SQLite -->|"opt in and fresh"| Claim
    Claim -->|"cooldown or no channel"| Suppress
    Claim -->|"bounded attempt"| Adapter
    Adapter -->|"accepted or uncertain"| RecordOutcome
```

Follow the labelled transitions. These names explain decisions, not literal API values.

??? info "Read the path as text"

    | From | Condition or interaction | To |
    | --- | --- | --- |
    | CommittedObserve | evaluate change | Transition |
    | Transition | atomic event and outbox | SQLite |
    | SQLite | acknowledge locally | Acknowledged |
    | Acknowledged | recovery or recurrence | Transition |
    | SQLite | opt in and fresh | Claim |
    | Claim | cooldown or no channel | Suppress |
    | Claim | bounded attempt | Adapter |
    | Adapter | accepted or uncertain | RecordOutcome |


Sources · [storage_watch.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch.py) · [storage_watch_db.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_db.py) · [storage_watch_delivery.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_delivery.py) · [storage_watch_native.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_native.py)

**storage-watch · status** · [storage-watch.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/storage-watch.schema.json)

`recorded`, `no_store`, `unavailable`, `acknowledged`, `already_acknowledged`, `enabled`, `disabled`, `accepted_by_adapter`, `deferred`, `failed`, `uncertain`

## R01 accounting {#schema-dev_storage_accounting_sqlite}

Only declared foreign keys are drawn. Read the parent on the left. A shared field name alone establishes no foreign key.

```mermaid
erDiagram
    accTitle: R01 accounting
    accDescr: Schema declarations and explicit references only
    ledger_generation {
        INTEGER id
        TEXT binding
        TEXT generation
        TEXT publication
        BLOB state
        INTEGER sequence
        TEXT reconcile_after
    }
    namespace_coverage {
        TEXT namespace
        TEXT generation
        BLOB body
    }
    artifact_observation {
        TEXT namespace
        TEXT artifact_key
        TEXT metadata_path
        TEXT logical_path
        TEXT scope
        BLOB body
        INTEGER proof_complete
        INTEGER refresh
        INTEGER sequence
    }
    proof_group {
        TEXT group_id
    }
    proof_member {
        TEXT group_id
        TEXT path
        TEXT stamp
    }
    artifact_proof {
        TEXT namespace
        TEXT artifact_key
        TEXT group_id
    }
    allocation_identity {
        TEXT namespace
        TEXT artifact_key
        TEXT inode
        INTEGER allocated
        TEXT member_path
    }
    proof_group ||--o{ proof_member : references
    proof_group ||--o{ artifact_proof : references
    artifact_observation ||--o{ artifact_proof : references
    artifact_observation ||--o{ allocation_identity : references
```

??? info "Columns, constraints and indexes"

    ```sql
    CREATE TABLE ledger_generation (
        id INTEGER PRIMARY KEY CHECK(id=1), binding TEXT NOT NULL,
        generation TEXT NOT NULL, publication TEXT, state BLOB,
        sequence INTEGER NOT NULL DEFAULT 0, reconcile_after TEXT
    );
    CREATE TABLE namespace_coverage (
        namespace TEXT PRIMARY KEY, generation TEXT NOT NULL, body BLOB NOT NULL
    );
    CREATE TABLE artifact_observation (
        namespace TEXT NOT NULL, artifact_key TEXT NOT NULL,
        metadata_path TEXT NOT NULL, logical_path TEXT NOT NULL,
        scope TEXT NOT NULL, body BLOB NOT NULL, proof_complete INTEGER NOT NULL,
        refresh INTEGER NOT NULL DEFAULT 0, sequence INTEGER NOT NULL,
        PRIMARY KEY(namespace,artifact_key)
    );
    CREATE INDEX artifact_by_metadata ON artifact_observation(namespace,metadata_path);
    CREATE INDEX artifact_by_scope ON artifact_observation(namespace,scope);
    CREATE INDEX artifact_refresh ON artifact_observation(refresh,sequence);
    CREATE TABLE proof_group (group_id TEXT PRIMARY KEY);
    CREATE TABLE proof_member (
        group_id TEXT NOT NULL REFERENCES proof_group(group_id) ON DELETE CASCADE,
        path TEXT NOT NULL, stamp TEXT NOT NULL, PRIMARY KEY(group_id,path)
    );
    CREATE TABLE artifact_proof (
        namespace TEXT NOT NULL, artifact_key TEXT NOT NULL,
        group_id TEXT NOT NULL REFERENCES proof_group(group_id),
        PRIMARY KEY(namespace,artifact_key,group_id),
        FOREIGN KEY(namespace,artifact_key) REFERENCES
          artifact_observation(namespace,artifact_key) ON DELETE CASCADE
    );
    CREATE INDEX artifact_proof_group ON artifact_proof(group_id);
    CREATE TABLE allocation_identity (
        namespace TEXT NOT NULL, artifact_key TEXT NOT NULL,
        inode TEXT NOT NULL, allocated INTEGER NOT NULL CHECK(allocated>=0),
        member_path TEXT NOT NULL,
        PRIMARY KEY(namespace,artifact_key,inode),
        FOREIGN KEY(namespace,artifact_key) REFERENCES
          artifact_observation(namespace,artifact_key) ON DELETE CASCADE
    );
    CREATE INDEX allocation_inode ON allocation_identity(inode);
    ```


Schema owner · [dev_storage_accounting_sqlite.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/dev_storage_accounting_sqlite.py)

## Watch outbox {#schema-storage_watch_db}

Only declared foreign keys are drawn. Read the parent on the left. An event can have at most one delivery row. A shared field name alone establishes no foreign key.

```mermaid
erDiagram
    accTitle: Watch outbox
    accDescr: Schema declarations and explicit references only
    control {
        INTEGER id
        TEXT workspace
        TEXT config
        TEXT binding
        TEXT observed
        TEXT run
        INTEGER complete
        INTEGER lost
        INTEGER last_sent
    }
    alerts {
        TEXT fingerprint
        TEXT alert_id
        INTEGER occurrence
        TEXT rule
        TEXT resource
        TEXT producer
        INTEGER level
        TEXT state
        TEXT first_seen
        TEXT last_seen
        TEXT ack
        INTEGER uncertain
        TEXT binding
        TEXT reason
        INTEGER value
        INTEGER target
        TEXT run
        TEXT head
        TEXT tree
        TEXT policy
        TEXT coverage
        TEXT latest
    }
    alert_events {
        TEXT event_id
        TEXT alert_id
        INTEGER occurrence
        TEXT kind
        INTEGER recorded
        TEXT rule
        TEXT resource
        TEXT producer
        INTEGER level
        TEXT state
        TEXT reason
        TEXT last_seen
        TEXT run
        TEXT head
        TEXT tree
        TEXT policy
        TEXT coverage
    }
    notification_deliveries {
        TEXT event_id
        TEXT adapter
        TEXT status
        INTEGER attempts
        TEXT token
        INTEGER changed
        INTEGER due
        INTEGER expires
    }
    alert_events ||--o| notification_deliveries : references
```

??? info "Columns, constraints and indexes"

    ```sql
    CREATE TABLE control (
     id INTEGER PRIMARY KEY CHECK(id=1), workspace TEXT NOT NULL, config TEXT NOT NULL,
     binding TEXT, observed TEXT, run TEXT, complete INTEGER, lost INTEGER, last_sent INTEGER DEFAULT 0
    );
    CREATE TABLE alerts (
     fingerprint TEXT PRIMARY KEY, alert_id TEXT UNIQUE NOT NULL, occurrence INTEGER NOT NULL,
     rule TEXT NOT NULL, resource TEXT NOT NULL, producer TEXT NOT NULL,
     level INTEGER NOT NULL CHECK(level IN (1,2)), state TEXT NOT NULL CHECK(state IN ('open','resolved')),
     first_seen TEXT NOT NULL, last_seen TEXT NOT NULL, ack TEXT, uncertain INTEGER NOT NULL,
     binding TEXT NOT NULL, reason TEXT NOT NULL, value INTEGER, target INTEGER,
     run TEXT NOT NULL, head TEXT NOT NULL, tree TEXT NOT NULL, policy TEXT NOT NULL,
     coverage TEXT NOT NULL, latest TEXT NOT NULL
    );
    CREATE INDEX priority ON alerts(state,level DESC,last_seen DESC);
    CREATE TABLE alert_events (
     event_id TEXT PRIMARY KEY, alert_id TEXT NOT NULL, occurrence INTEGER NOT NULL, kind TEXT NOT NULL,
     recorded INTEGER NOT NULL, rule TEXT NOT NULL, resource TEXT NOT NULL, producer TEXT NOT NULL,
     level INTEGER NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL, last_seen TEXT NOT NULL,
     run TEXT NOT NULL, head TEXT NOT NULL, tree TEXT NOT NULL, policy TEXT NOT NULL, coverage TEXT NOT NULL
    );
    CREATE INDEX chronology ON alert_events(recorded DESC);
    CREATE TABLE notification_deliveries (
     event_id TEXT PRIMARY KEY REFERENCES alert_events(event_id), adapter TEXT NOT NULL,
     status TEXT NOT NULL, attempts INTEGER DEFAULT 0, token TEXT, changed INTEGER NOT NULL,
     due INTEGER NOT NULL, expires INTEGER NOT NULL
    );
    CREATE INDEX pending ON notification_deliveries(status,due);
    CREATE INDEX attempts ON notification_deliveries(token);
    ```


Schema owner · [storage_watch_db.py](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/scripts/dev/lite/storage_watch_db.py)

## Durability and recovery

R01 publishes a generation only after checking coverage, source and dirty revisions. Its generation and namespace records are associated by protocol. Watch writes an event and any eligible outbox entry atomically. The claim precedes delivery and the outcome follows it. Interrupted attempts can remain uncertain.

P3 operations, approval and receipts remain separate from derived history. R02 rollover and R03 settlement retain pending and terminal evidence. R04 binds local intent to the shared transaction. Never restore a database alone to resolve these journals. Preserve all sides and request review.

[p3-operation.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-operation.schema.json) · [p3-receipt.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p3-receipt.schema.json) · [p5-r02-measurement-rollover-pending.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r02-measurement-rollover-pending.schema.json) · [p5-r03-retained-incomplete-receipt.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r03-retained-incomplete-receipt.schema.json) · [p5-r04-local-intent.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r04-local-intent.schema.json) · [p5-r04-coordination.schema.json](https://github.com/dexter-lab-ctrl/pocket-lab-lite/blob/main/contracts/dev-storage/p5-r04-coordination.schema.json)

[Watch transitions](../../../development/storage/watch.md) · [Reading trends](../../../development/storage/insights.md)
