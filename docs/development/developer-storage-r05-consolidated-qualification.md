# Developer Storage P5 R05 — consolidated qualification

## Status

`P5 R05 — CONSOLIDATED SINGLE-OWNER DEV/TEST QUALIFICATION VERIFIED — OWNER ACCEPTED`

This document is the canonical scope and evidence summary for the bounded P5
R05 consolidation. It is deliberately separate from the historical R01–R04
qualification records. The accepted status is:

> **P5 R05 — CONSOLIDATED SINGLE-OWNER DEV/TEST QUALIFICATION VERIFIED — OWNER ACCEPTED**

The earlier qualified documentation revision is `d1122df5f304404279022ea1ce9d03670ce5b3c7`
with tree `7950d22cc34bba382c48ddb3a5985f5c45a52611`; its exact-head CI run
`51943590382` passed all required jobs. The current final source head and exact-head
CI are authoritative in PR #672 and the private R05 ledger. This page intentionally
does not self-reference its own documentation commit. No status in this document
grants operational, production, release, device or NAS authority.

## Objective and authority boundary

R05 qualifies the existing Development Storage Framework as an integrated,
developer-only system. It reuses the P1A–P4 and R01–R04 implementations and
adds only the residual integration correction and regression needed for
maintenance to coexist with the separately owned R02 and R04 child domains.

The retained model is one trusted local Owner environment and one disposable
native Dev-PC/WSL2 test workspace at a time. Read-only status and preview remain
free of lifecycle effects. Observe remains report-only, producer reservations
remain owner-bound, and unresolved or protected evidence remains conservative.

R05 does not establish independent-host or root-adversary assurance, arbitrary
external producer/writer coordination, continuous peak measurement, optimized
stage admission, unattended operational activation, Enhanced qualification,
production, live-device or NAS assurance. P6 and P7 remain separate work.

## Integrated architecture

```mermaid
flowchart LR
    P1A[P1A source and lifecycle ownership] --> P2[P2 policy, retention and deterministic selection]
    P2 --> P3[P3 lifecycle, references, holds and recovery]
    P3 --> P4[P4 producer receipts, custody and Standard admission]
    P4 --> P5[P5 report-only maintenance coordinator]
    R01[R01 incremental accounting and SQLite publication] --> P5
    R02[R02 sampled telemetry and conservative admission] --> P5
    R03[R03 owner-bound interrupted-producer settlement] --> P4
    R03 --> P5
    R04[R04 enrolled cross-workspace serialization] --> R03
    R04 --> P5
    P5 --> E[Sanitized bounded results and retained evidence]
```

R01–R04 are coordination and evidence layers, not replacement authorities:

| Layer | Integrated responsibility | R05 treatment |
| --- | --- | --- |
| P2 | Policy, producer registry, retention, protection and deterministic selection | Reused; unknown, stale, held and protected rows remain non-actionable |
| P3 | Lifecycle state, references, holds, authorized effects and recovery | Reused; R05 performs no lifecycle mutation |
| P4 | Producer ownership, receipts, custody and Standard admission | Reused; fixtures are not actual producer execution |
| R01 | Incremental observation, allocation accounting and SQLite publication | Current integrated regression exercises publication, dirty notification and repeat observation |
| R02 | Sampled measurement and stage-aware admission | Historical native evidence reused with current conservative fallback fixtures; its independently owned publication domain is type-checked but not adopted by P5 |
| R03 | Durable owner-bound interruption recovery and idempotent settlement | Historical actual native recovery and current regression reused |
| R04 | Shared enrolled-workspace serialization and reconciliation | Historical actual native contention/recovery and current maintenance seam regression reused |
| P5 | Bounded report-only maintenance, pressure and planning | Current candidate under final qualification |

## Evidence classes and provenance

These evidence classes are not interchangeable:

1. **Historical protected qualification** — the original P5 ledger and its
   27 PASS / 3 PARTIAL R01 disposition remain unchanged.
2. **Historical actual native evidence** — R02/R03/R04 native source-package,
   interruption and two-workspace observations retain their original source
   SHA, tree and tool provenance. They are not relabeled as R05 execution.
3. **Current-source focused and cumulative regression** — tests run against the
   current R05 candidate and recorded with the exact candidate SHA/tree.
4. **Current isolated observation** — a disposable native Observe trial, if
   executed, is recorded separately from producer execution and CI.
5. **Exact-head CI** — required GitHub Actions jobs for the final pushed head.
6. **Owner acceptance and operational/production qualification** — separate
   future decisions; neither is implied by this document.

The authoritative pre-R05 baseline is `35810d65ef3dc9528ea2cf6318db953b6a5251aa`
with tree `88dc4fac97962b3aca8507b20ff12a55b3434c51`. Historical references
reconciled for R05 are:

| Reuse | Historical identity and source | Evidence retained |
| --- | --- | --- |
| R01 / PR #668 | protected P5 completion `d90578c89c7ec9f9544c3a0a3dadab43e40916f4`; PR merge `f6416d491df61f71a09f1d6fa195ead3abe1e92e` | Managed-allocation aggregation; 27 PASS / 3 PARTIAL historical ledger remains protected |
| R03 / PR #669 | PR head `43949a2cc276da1c77b1f82bdcd2acd61c6b9c64`; merge `07ee23f23814fe175fd923f2fa822dab7b662135` | Actual native interrupted source-package recovery, exact settlement, idempotent replay and subsequent admission |
| R02 / PR #670 | PR head `b8dca7171dccf3bd99096a9e958acadaf7c15b6d`; merge `c34267d4fdc92e2b4b1bc025790ac9ff3fdfec5d` | Two successive actual native source-package measurements, independent reservation bindings and conservative full-peak fallback |
| R04 / PR #671 | corrected candidate `34c25aa441734345f05b76a1a82164cd3df90c01`; current main `35810d65ef3dc9528ea2cf6318db953b6a5251aa`; tree `88dc4fac97962b3aca8507b20ff12a55b3434c51` | Native two-workspace exclusion/recovery, Syft-backed source-package evidence and exact-head CI run `51926589766` |
| R04 native source-package evidence | source `44feee17173150f0b630ee295c29b10fdc9d0437`; evidence tree `7709…`; Syft `1.50.0` | Actual disposable native evidence from the prior candidate, reused only where source applicability is justified |

The historical canonical-checkout reservation
`ae5022fbb2074fee9e075d5fa6207aa4` is outside R05 and remains protected and
unchanged. It is not a qualification workaround.

## P5.0–P5.8 retained-scope matrix

| Requirement | Current implementation and acceptance criterion | Evidence identity/class | R05 disposition |
| --- | --- | --- | --- |
| P5.0 source baseline and authority reconciliation | Current source is pinned to the accepted R05 candidate; P1A–P4 and R01–R04 authority boundaries are mapped without rewriting historical ledgers | Current Git source, PR #672 and the private R05 ledger; the earlier qualified documentation revision is retained above | `VERIFIED` |
| P5.1 strict defaults, review thresholds and protected namespace | `dev_storage_policy.py`, `contracts/dev-storage/policy.json`, `dev_storage_maintenance.py`; report-only defaults, known child-directory types and protected/unknown rows do not become plans | P5 policy/admission regression plus the focused R02/R04 namespace regression; unknown root siblings remain `P5_PUBLICATION_UNCERTAIN` | `VERIFIED` for retained bounded behavior; operational activation remains deferred |
| P5.2 bounded observations, cursor continuity, accounting and pressure | `dev_storage_maintenance.py`, `dev_storage_accounting_sqlite.py`, `dev_storage_observation.py`; incremental dirty/cursor observation and stale/unknown pressure remain conservative | R01 historical evidence plus current exact-candidate cumulative regression and R05 seam test | `VERIFIED` |
| P5.3 deterministic derivative/package proposals | Existing exact P4 review path and deterministic selection; Enhanced routes and unqualified package paths remain deferred | P2/P4 source and historical qualification evidence plus current cumulative regression | `VERIFIED` for the retained Standard/report-only route; Enhanced and broader package qualification remain deferred |
| P5.4 producer admission and reservations | `dev_storage_reservation.py`, R02 measurement and existing P4 producer authority; full peak is retained when telemetry is invalid, stale, incomplete or unqualified | R02 actual native evidence, R03/R04 historical evidence and current admission regression | `VERIFIED` for bounded Single-Owner Dev/Test admission; no continuous peak claim |
| P5.5 common mode coordinator and fences | `dev_storage_maintenance.py` delegates lifecycle authority to P3/P4, type-checks separately owned R02/R04 children and preserves their reservation fences | Current R05 integration fixture and exact-candidate cumulative R03/R04 regressions | `VERIFIED` |
| P5.6 disabled Observe scheduler and cadence/coalescing | Existing scheduler is disabled by default; fixtures cover cadence, missed-run, concurrency and disabled/unauthorized modes | Scheduler regression; no operational timer is started | `VERIFIED` for the bounded fixture-only route; unattended activation deferred |
| P5.7 CLI, bounded state and source/profile-bound export | Existing maintenance CLI/status/preview/export paths return sanitized, source-bound results and never grant execution | Orchestration, state and export regressions plus isolated native observation | `VERIFIED` |
| P5.8 schemas, tests, CI and canonical documentation | Contracts, focused R05 test, Taskfile target, generated documentation and exact-head CI are required | Current candidate, generated outputs, PR #672 and its final exact-head CI record | `VERIFIED` |

## Q0–Q10 qualification matrix

| Gate | Retained scope and evidence | Disposition |
| --- | --- | --- |
| Q0 | Baseline, source identity and historical R01–R04 reconciliation | `VERIFIED` at the exact candidate; historical records remain unchanged |
| Q1 | Static contracts, schemas, configuration and registry | `VERIFIED` by current source and existing focused contract tests; final cumulative rerun recorded in the private ledger |
| Q2 | Modes, retention, protection and authorization boundaries | `VERIFIED` by existing P2/P5 fixtures; no lifecycle effect is authorized by R05 |
| Q3 | Incremental observation, accounting, pressure and dirty/cursor continuity | `VERIFIED` by the exact-candidate cumulative regression and R05 dirty-notification fixture |
| Q4 | Deterministic planning and bounded selection | `VERIFIED` for the retained Standard/report-only route; Enhanced remains deferred |
| Q5 | Admission, reservations and R02 telemetry | `VERIFIED` for conservative bounded admission; invalid or uncertain telemetry retains full peak |
| Q6 | Common orchestration, interruption and R03/R04 recovery | `VERIFIED` by reused historical evidence plus current R03/R04 regressions; R05 does not rerun producer campaigns |
| Q7 | Scheduler cadence, concurrency, state and result publication | `VERIFIED` for fixture-only disabled/unauthorized behavior; unattended scheduler activation is deferred |
| Q8 | Selected actual Dev-PC observation and isolated Observe trial | `VERIFIED` by the disposable native Observe record at the exact candidate; no producer process was started |
| Q9 | Compatibility, redaction, documentation and repository quality | `VERIFIED` by exact-head CI and generated-doc checks; local Node/npm/npx and Java-version gaps remain explicitly recorded |
| Q10 | Exact-head CI, consolidated evidence and PR #672 finalization | `VERIFIED` for the pushed final head and PR #672; Owner acceptance is recorded in this accepted R05 disposition |

## R05 residual correction

The integrated maintenance namespace originally rejected the independently
owned R02 child `.pocketlab-dev/storage-p5/r02-measurements` while accepting the
bounded R04 child `.pocketlab-dev/storage-p5/r04`. This made the shared P5 root
scanner unable to coexist with a valid R02 publication record.

The correction is intentionally narrow: the P5 root allowlist accepts the
`r02-measurements` and `r04` directory types, validates only their directory
type, and does not parse, adopt, mutate or clear either authority's records.
Unknown root entries still fail with `P5_PUBLICATION_UNCERTAIN`; each child
authority continues to validate its own custody and records. The focused
regression in `tests/dev/test_dev_storage_p5_r05.py` creates valid R02 state and
R04 enrollment, proves status/preview and repeat accounting preserve both,
keeps active reservations fail-closed, and verifies an unknown sibling is
rejected.

## Storage and environment boundary

Guest filesystem bytes/inodes and the physical backing-volume observation are
captured independently at initial, milestone and final checkpoints. They are
never added together. The source remains portable and does not hardcode the
Dev-PC backing-volume identity. The historical H: placement is a host-specific
observation, not a universal source requirement.

No VHDX compaction, NAS operation, broad cleanup, duplicate evidence copy or
destructive reset is part of R05. The private evidence package retains
`ledger.json`, `checkpoints.jsonl`, `transcript.md` and `final-report.md` under
the Owner-review report directory outside the tracked repository.

## Finalization record

The R05 record is finalized without replacing historical evidence:

- Base: `35810d65ef3dc9528ea2cf6318db953b6a5251aa`, tree
  `88dc4fac97962b3aca8507b20ff12a55b3434c51`. The earlier qualified
  documentation revision was `d1122df5f304404279022ea1ce9d03670ce5b3c7`, tree
  `7950d22cc34bba382c48ddb3a5985f5c45a52611`; the current final head and
  exact-head CI remain in PR #672 and the private R05 ledger to avoid a
  self-referential commit hash.
- Branch: `feat/dev-storage-r05-bounded-qualification`; draft PR #672,
  titled `feat(dev-storage): P5 R05 consolidated Single-Owner Dev/Test
  qualification`.
- Focused R05: `task lite:dev:storage:p5:r05` — `2 passed` with the R02/R04
  namespace regression.
  Exact-candidate cumulative regression:
  `task lite:dev:storage:p5:regression` — `219 passed in 192.66s`.
- Native Observe: controlled disposable WSL2/ext4 workspace pinned to the
  candidate; status and preview had no lifecycle effects, the first run
  deferred with complete accounting, the repeat returned `no_work`, state
  remained bounded, and `execution_authorization=false` throughout.
- `task lite:docs:generate` passed with the browser projection within the
  existing `10,000,000` byte budget. Local `task lite:docs:check`
  and `task lite:check` stopped only at unavailable local Node/npm/npx and the
  pinned Java-version mismatch; the remote exact-head CI run
  `51943590382` passed the repository jobs, including docs, quick Lite,
  mocked integration, redaction and evidence.
- Python compilation and `git diff --check` passed. No producer process,
  lifecycle mutation, production, release, device or NAS operation occurred.

The Owner acceptance record, storage observations and deferred boundaries are
retained in the private R05 evidence package. This
document must not be read as merge, release, deployment or production
authorization.
