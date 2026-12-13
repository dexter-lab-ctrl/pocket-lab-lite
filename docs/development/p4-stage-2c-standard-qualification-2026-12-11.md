# Pocket Lab Lite — P4 Stage 2C Standard Qualification Attempt

Date: 2026-12-11

## Disposition

`BLOCKED — FORMAL STANDARD DEVELOPMENT QUALIFICATION NOT CLOSED`.

The executable Stage 2C runner was invoked against the clean current candidate and executed the Standard profile sequentially. It completed and individually signed 20 of the 39 required Standard cases, including Q4-001 through Q4-004. It stopped at Q8-003 before producing a receipt because the authoritative exact-allocation prerequisite was unavailable. The aggregate verifier was not run on incomplete evidence, no qualification-completion record was emitted, and no read-only replay or archive was authorized.

Enhanced execution remained zero. This is not an Enhanced deferral failure: Q8-003 is Standard HISTORICAL_COMPATIBILITY and is a mandatory current-source receipt in the Stage 2C selection.

## Exact identities

| Property | Verified value |
| --- | --- |
| Candidate source HEAD | 1f15b23ea628b994a9b380f68f9c6d46b7f106ac |
| Candidate source tree | 9acdf1c0862e8cc6c8b864a42fe5be00dfe85967 |
| Contract fingerprint | 16e3f9e5f43206cf73bde8837f7746c8360b41fd2ef95a14b657e2e0743ef9a3 |
| Catalog digest | 4bc1bc9991e8dba7c12e51ad6add682793426dc5383bcdcd16200c862315dce9 |
| Integration digest | 4b28d8c7c046016269dff315eb2e29bd1ceaaa85c1a1eaa935ac0d37a0ed3938 |
| Qualification run | 80c1221ce11b431bb4d843b8a3697e91 |
| Evidence root | /home/dj/p4s/stage2c-standard-20261211T212000Z |
| Owned checkout | /home/dj/p4s/pocketlab-p4-qualification-80c1221ce11b431bb4d843b8a3697e91 |
| Owned scratch | /home/dj/p4/p4-80c1221c |

The source candidate was clean and source-bound at execution. The current catalog was re-read at run time: 59 total cases, 39 Standard, 20 Enhanced, and 20 registered operation scopes.

## Qualification execution

The supported entry point was the Taskfile target lite:dev:storage:p4:c4-c6:standard:qualify, using scripts/dev/lite/dev_storage_p4_standard_qualify.py and the run-scoped Syft 1.50.0 tool path required by Q4-004. The run exited 2 with P4_STAGE2C_CASE_EXECUTION_FAILED at Q8-003.

Current-source receipts were independently read back through the repository receipt/evidence verifier for these 20 cases:

Q0-001, Q1-001, Q2-001, Q3-001, Q3-002, Q5-001, Q6-001, Q7-001, Q7-002, Q8-001, Q8-002, Q9-001, Q10-001, Q11-001, Q11-002, Q12-001, Q4-001, Q4-002, Q4-003, Q4-004.

Q8-003 is blocked. The remaining 18 Standard producer/lifecycle/recovery cases were not started after the mandatory case failed: Q8-004 through Q8-013, Q8-018, Q8-019, Q9-002 through Q9-005, and Q9-010 through Q9-011.

Q4-001 documentation publication, Q4-002 managed mocked-browser publication, Q4-003 validation/assurance publication, and Q4-004 managed package publication completed with current-source signed receipts. Q4-004 required the separately installed, run-scoped Syft 1.50.0 tool; its binary was verified before execution. No lifecycle or recovery receipt from Q8-004 onward is present in the current run.

## Blocking prerequisite

Q8-003 is classified by the authoritative catalog as Standard HISTORICAL_COMPATIBILITY. Its contract requires an independent exact-head review, a fresh separate-UID Linux FUSE fixed-block allocation filesystem, an independently pinned allocation public key and signed socket service, a fresh mount, and the reviewed resource/delegation boundary. The source-owned service explicitly forbids automatic mounting, package installation, trust provisioning, or guessed allocation evidence.

The current review records contain no allocation descriptor and the source verifier rejects them with P4_ALLOCATION_INDEPENDENT_REVIEW_REQUIRED. The Dev-PC has no pyfuse3 or trio in the approved repository environment, no reviewed allocation service/mount, and no separately approved service provisioning. findmnt shows the checkout on ordinary ext4 and no qualification FUSE mount. The only current qualification process check is quiescent; unrelated Playwright MCP processes were not terminated.

A local allocator unit fixture is not a substitute: it validates virtual allocator semantics but cannot satisfy the case's separate-UID mount, signed service, or independent terminal-proof contract. No synthetic substitution or historical receipt transfer was used.

## Evidence and reconciliation

The failed run contains 20 signed current-source receipts and a failure record. Its journal read-only status is integrity ok, count 4, active reservations 0, and all 4 reservations released. No automated aggregate review, standard-result.json, qualification-completion.json, or read-only-replay.json exists because the required 39-case evidence set was never complete.

All failed-run local evidence and its owned checkout remain preserved. The run evidence contains 4,482 files and 446,903,052 bytes; these figures are inventory only, not archive eligibility. The private disposable executor key remains local and is not committed or eligible for archival. No NAS was accessed, no archive or partial archive was created, and no local evidence was deleted.

## Targeted validation

| Check | Result |
| --- | --- |
| Current-source Standard selector | PASS — 39 selected, 20 Enhanced excluded |
| Exact allocator filesystem regressions | PASS — 6 |
| Standard aggregate/profile tests | PASS — 15 |
| C2 authority/accounting compatibility | PASS — 15 |
| C4 regression lane | PASS — 17 |
| C5 regression lane | PASS — 33 |
| C6 regression lane | PASS — 35 |
| P4 static compile and selector tests | PASS — 8 |
| Current-source individual receipt readback | PASS — 20 receipts |
| Formal aggregate verification | NOT RUN — mandatory receipt missing |
| Read-only aggregate replay | NOT RUN — no qualified result |
| task lite:check | NOT RUN by policy |
| task lite:docs:check | NOT RUN by policy |

A nonexistent target name, lite:dev:storage:p4:static, was checked once and rejected by Task as an unavailable task; no source or runtime state changed. The repository-supported qualification:static target was then run successfully.

## Authority boundary

execution_authorization=false, operational_trust=false, and qualification_granted=false. C4 controller/runtime actual Enhanced cases and C6B actual managed-cache cases remain excluded; Enhanced execution count is zero. Standard closure cannot be claimed until Q8-003 and the remaining 18 current-source cases are completed, reviewed, reconciled, and accepted by the aggregate verifier.

## Required continuation

Obtain the separately authorized and independently reviewed Q8-003 allocation prerequisite, including the service/mount/delegation boundary, then run a fresh exact-source 39-case qualification. Do not reuse this partial run as a qualified result. Bind any new receipts to the new run identity and exact candidate. Only after aggregate verification and read-only replay pass may the qualified evidence-only archive gate be evaluated. External NAS archival remains deferred and fail-closed for this blocked run.

Stage 2D read-only qualification review is not ready. The precise blocker is Q8-003's unavailable authoritative exact-allocation fixture; Enhanced deferral remains non-blocking for all otherwise applicable Standard cases.
