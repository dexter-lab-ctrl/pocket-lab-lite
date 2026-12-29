# Development Storage source census

Baseline `265c09b83a834f5886aea8bbd65422b56acda2fe`, tree `089fe5b4690eef311c6f44010f0d682c23e34459`. This is a source review on 2026-12-29. Qualification of the portal is pending.

The root Taskfile declares 138 public definitions in the exact storage namespace including its root. No direct storage alias, internal definition or additional match in the seven flattened includes (core, UI, docs, README, release, parity and Windows). Public discovery does not imply permission. The generator must derive the new set on each run. Nested package source steps and P2 regression calls remain edges. Scratch preparation is internal. The qualification namespace, docs browser run and release dry-run are adjacent journeys.

| ID | Primary sources under scripts/dev/lite unless qualified | Projection and authority | Evidence boundary |
| --- | --- | --- | --- |
| history | [Lifecycle record](../../docs/development/developer-storage-lifecycle.md), docs_scratch_lifecycle.py | Context, P0/P0.5 evidence, P1A owner cleanup, P1B historical inventory | Historical relief only. No migration of old anchors. |
| policy | dev_storage_policy.py, contracts/dev-storage/{policy,producer-registry}.json | P2 decision and capacity defaults, policy tasks | Report-only, #664–665 |
| lifecycle | dev_storage_manager.py, dev_storage_execution.py, p3-*.schema.json | P3 plan, approval, effect, receipt and recovery | #666, local proof only |
| producers | dev_storage_references.py, dev_storage_profiles.py, dev_storage_activation.py, p4-*.schema.json | Registry IDs, producer lifecycle, authority, consumer and lease graph | #667 Standard. Enhanced remains separate. |
| maintenance | dev_storage_maintenance.py, p5-maintenance.json | Observe, preview, modes, reporting | #668 and #672–673, disabled defaults distinguished from one host |
| allocation | dev_storage_accounting_sqlite.py, dev_storage_allocation.py | R01 accounting and schema | #668 incomplete coverage, totals unknown |
| peaks | dev_storage_r02_measurement.py | R02 admission and rollover | #670, #676 sampled |
| recovery | dev_storage_p5_recovery.py, dev_storage_p5_abandonment.py, dev_storage_p5_retained_incomplete.py | R03 original evidence, proposal, settlement | #669 partial then #674–675 specific remedies |
| coordination | dev_storage_r04_coordination.py | R04 enrollment, claim and settlement | #671 bounded participants |
| schedule | dev_storage_schedule.py | R05 Observe timer | #672–673, no unattended execution grant |
| terminal | storage_catalog.py, storage_terminal.py, storage_views.py, storage_console.py, storage_productivity.py, .vscode/tasks.json | Task routes, help and preflight | #677–678 fixtures |
| insights | storage_observations.py, storage_insights.py | Derived JSON | #678 comparable history required |
| watch | storage_watch*.py, storage-watch/windows/Program.cs, derived-producer-registry.json | Alert SQLite, outbox and desktop | #679–680 bounded, no banner or real future schedule proof |
| trust | qualification_trust_capsule.py, qualification_ql_i.py, qtc-*.schema.json, qli-*.schema.json | Protected host, authority zones, QL-V | No qualification by documentation |

The authored handbook lives in [Build & Test](../../docs/development/storage/index.md). Its generated sibling under docs/generated/development/storage belongs to the static adapter. Model relationships and scoped PR evidence are editorial inputs. The global architecture remains the runtime authority. The Codebase Map remains the Git inventory. Missing private evidence, current local settings, production, independent hosts, macOS, NAS, compaction and P6/P7 cannot be inferred from a merge.
