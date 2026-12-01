# Trusted Lifecycle T0–T5 qualification evidence

This bundle records the exact sanitized outputs retained for the final
qualification continuation. It does not contain credentials, private keys,
session material, raw device identifiers or production authority.

## Candidate identities

| Evidence | Baseline | Candidate | Disposition |
| --- | --- | --- | --- |
| Live trust, trusted time, policy and coordinated cutover | `9bc53ce047c800be71cd76f1a37e79659af1ca4d` | `4f5ec5e9a4384caea9ab8a18a3b90988200d4e60` | PASS for isolated cutover |
| Physical Android System UI and performance | `9bc53ce047c800be71cd76f1a37e79659af1ca4d` | `7e1eb438682e65d3dddb1208e40502f2c62f69f6` | Physical fixture/performance evidence |
| Final qualification-controller correction | `9bc53ce047c800be71cd76f1a37e79659af1ca4d` | `2ee5faeaf143fcc5cbeac619526d180afbfafc1d` | Terminal recovery cannot be reported as PASS |

The final correction is qualification orchestration only. It does not change
the runtime-bearing source qualified by the live cutover or the Android lane.

## Live isolated result

- Candidate release trust and independent trusted-time observations passed
  through the real isolated runtime path.
- Human Owner evidence was backend-confirmed and bound to
  `lifecycle.release.prepare`.
- The native coordinated owner committed a distinct baseline-to-candidate
  transition and independently observed FastAPI, worker, supervisor,
  reconciler, installed artifact, source inventory, OPA, frontend, SQLite
  migration ledger and coordinated generation convergence.
- The target generation was observed as
  `backend-4f5ec5e9a438-e914a76b18e2`, with three consecutive healthy
  observations.
- The retained journal is terminal (`committed`). It is not recovery evidence.

## Physical Android result

The exact-head Android lane verified standard-user CDP, ARM64 staging,
isolated migration/integrity checks, candidate startup and 13 safe System UI
interactions. The UI evidence is explicitly marked
`isolated_candidate_ui_fixture` with `live_backend_summary=false`; it is not
claimed as live backend-projected lifecycle-state evidence.

The System-only performance run used three repetitions over nine interactions:
0/9 absolute target passes, 0/9 wider hard-gate passes, eight `MIXED` and one
`PLATFORM_DOMINATED`, with zero `APP_INCREMENTAL_COST` findings. Thresholds
were not changed and the result remains a documented residual.

## Remaining qualification boundary

Actual interrupted-operation startup reconciliation, separately authorized
recovery and the deliberately newer-write-preservation scenario remain
`NOT RUN` for this bundle. A terminal journal acknowledgement is now recorded
as `NOT_RUN`/blocked by the controller rather than being converted into a
recovery PASS. Production activation remains disabled.

The JSON files in this directory are the sanitized outputs copied from the
repository-owned qualification run and Android runner. Their filenames retain
the evidence role so generated documentation and PR review can distinguish
trust, authority, cutover, physical fixture and performance evidence.
