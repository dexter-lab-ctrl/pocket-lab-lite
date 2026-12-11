# POCKET LAB LITE — P4 C3-B

## ACTUAL EXECUTION, HISTORICAL EVIDENCE VERIFICATION, MIGRATION AND ANTI-ROLLBACK QUALIFICATION

### TARGETED LOCAL CODEX CONTINUATION

Act as one primary Codex agent on the existing WSL2 Ubuntu Dev-PC. No subagents, parallel coding, background agents, broad architecture expansion, Enhanced C2 expansion or C4–C8. Continue repository `dexter-lab-ctrl/pocket-lab-lite`, branch `feat/dev-storage-p4-producer-integration`, existing draft PR https://github.com/dexter-lab-ctrl/pocket-lab-lite/pull/667.

C3-A is **partial, authored and not executed**. Prioritize execution and qualification of the existing changes, with targeted corrections only for identified C3 source gaps or real defects. Do not mark C3 closed while mandatory source or operational requirements are unsatisfied.

Starting C3-A HEAD/tree: `0da2d9506db3bb6b9654555f1f7722d2e4107524` / `86bcfb434f0c02f3aec09a10f7b9ae4db4ab30e0`.
Final C3-A executable HEAD/tree: `8e179333bb0ec3e63c2b5838f9db2cc5abe1f157` / `4e14e8e3f9937c6b7237f0266e455cd5a1e3afec`.
The final published HEAD is its documentation-only child; obtain exact published HEAD/tree from PR Section 36, verify its parent and tree, and never reset.
Original C2 executable HEAD/tree: `3c30926389e370d1d5deb2a1a2431b70502abc47` / `a446557b64744ee7883d4f9e7bc0b3c705ff214f`.

## 1. Synchronize and inspect

```bash
cd ~/pocket-lab-lite
git status --short --branch
git fetch origin
git switch feat/dev-storage-p4-producer-integration
git merge --ff-only origin/feat/dev-storage-p4-producer-integration
git rev-parse HEAD
git rev-parse 'HEAD^{tree}'
git rev-parse '3c30926389e370d1d5deb2a1a2431b70502abc47^{tree}'
git rev-parse '8e179333bb0ec3e63c2b5838f9db2cc5abe1f157^{tree}'
git log --oneline 0da2d9506db3bb6b9654555f1f7722d2e4107524..HEAD
git diff --stat 0da2d9506db3bb6b9654555f1f7722d2e4107524..HEAD
git diff --stat 8e179333bb0ec3e63c2b5838f9db2cc5abe1f157..HEAD
```

If worktree dirty, branch advanced unexpectedly, or exact historical objects unavailable, preserve work, reconcile legitimate forward changes and stop if unsafe. No reset, rebase, force-push or merge main. Inspect [C3-A source record](p4-c3-a-source-completion.md), changed functions, exact authoritative callers and tests. Do not repeat the full repository investigation. Do not execute historical repository code.

## 2. Sequential bounded validation

Use existing pinned .venv Python, pytest, cryptography, jsonschema and Git. Prepare only missing verified dev tools in isolated paths. Use marker-owned private qualification roots beneath project-approved writable temp parent. No sudo, WSL changes, permanent services, additional VM, live cache, personal data, phone, NAS, runtime database, operational keys or production activation. No broad tasks or CI polling. Outer timeouts below are qualification caps, not measured resource results.

```bash
.venv/bin/python -m py_compile \
  scripts/dev/lite/dev_storage_activation.py \
  scripts/dev/lite/dev_storage_case_evidence.py \
  scripts/dev/lite/dev_storage_trust_anchor.py \
  scripts/dev/lite/dev_storage_anchor_service.py \
  scripts/dev/lite/dev_storage_c3_retained.py \
  tests/dev/test_dev_storage_p4_c3_historical.py \
  tests/dev/test_dev_storage_p4_trust_anchor.py \
  tests/dev/test_dev_storage_p4_migration_continuity.py \
  tests/dev/test_dev_storage_p4_authority.py
.venv/bin/python - <<'PY'
from pathlib import Path
import json
from jsonschema import Draft202012Validator
root = Path("contracts/dev-storage")
for name in ("p4-historical-source-association", "p4-historical-source-associations",
             "p4-anchor-migration-review", "p4-anchor-rotation-review",
             "p4-migration-history", "p4-migration-intent", "p4-migration-lineage",
             "p4-migration-reconciliation", "p4-trust-anchor-checkpoint",
             "p4-activation-event", "p4-qualification-case-receipt",
             "p4-qualification-case-bundle", "p4-qualification-case-catalog"):
    Draft202012Validator.check_schema(json.loads((root / (name + ".schema.json")).read_text()))
    print(name, "schema checked")
json.loads((root / "p4-source-reconciliation.json").read_text())
PY
timeout 600 task lite:dev:storage:p4:c3:historical
timeout 600 task lite:dev:storage:p4:c3:regression
timeout 600 env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q \
  tests/dev/test_dev_storage_p4_case_runner.py \
  tests/dev/test_dev_storage_p4_qualification.py \
  tests/dev/test_dev_storage_p4_c2_standard.py \
  tests/dev/test_dev_storage_p4_synthetic_case.py \
  tests/dev/test_dev_storage_p4_allocation_fs.py
```

The historical task runs tests/dev/test_dev_storage_p4_c3_historical.py with genuine Git objects. The existing C3 regression task runs test_dev_storage_p4_trust_anchor.py, test_dev_storage_p4_migration_continuity.py and test_dev_storage_p4_authority.py. For bounded actual disk-backed anchor and interruption fixtures:

```bash
timeout 120 env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q \
  tests/dev/test_dev_storage_p4_trust_anchor.py::test_migration_requires_independent_review_and_empty_ledger \
  tests/dev/test_dev_storage_p4_trust_anchor.py::test_local_migration_intent_precedes_import_and_reconciliation \
  tests/dev/test_dev_storage_p4_trust_anchor.py::test_ordered_migration_is_atomic_and_rejects_partial_prefix
```

These are disposable SQLite and real signed-exchange fixtures, not independently administered transport qualification. Record actual elapsed time and failures. Do not execute task lite:check, task lite:docs:check, full suites, broad browser builds, heavy scans, docs generation, full filesystem scans, unbounded stress or continuous CI polling.

## 3. Read-only retained C2 verification

Locate exact previous session-owned retained evidence through prior records, not a filesystem sweep. Pinned digest inventory: increment_8_c2_standard_closure in contracts/dev-storage/p4-source-reconciliation.json at the starting C3-A source. Original 22 receipts all bind to original C2 executable source/tree. Verify original signer public-key provenance through reviewed records. Prepare separate private JSON index keyed by exactly the 22 case IDs; each value has exactly path (relative within selected root, ending .signed.json) and public_key (original 64-character lowercase Ed25519 public key). Example shape: `{"Q4-001":{"path":"case-directory/Q4-001.signed.json","public_key":"<original public key>"}}` — include all 22 actual entries, never fabricate. Select explicit private evidence root and index parent; set EVIDENCE_ROOT and C3_INDEX to their reviewed absolute paths. No private keys or secrets.

```bash
timeout 900 .venv/bin/python scripts/dev/lite/dev_storage_c3_retained.py \
  --evidence-root "$EVIDENCE_ROOT" --index "$C3_INDEX"
```

Expected successful report contains 22 verified_receipts, historical source/tree, released state, execution_authorization=false, current_source_qualification=false, journal_verified=false and review_records_verified=false. Those last two false flags are deliberate. Independently verify actual reviews, prior signed receipts, journal integrity and 22 terminal releases using prior records and a safe read-only snapshot. Do not open original journal with a write-capable initializer or use immutable mode on live WAL. Inspect only explicitly selected files. For missing/mutated/substituted evidence, test on disposable copies or altered index, never modify originals. Missing proof blocks. No re-signing or uploading evidence. Preserve the 15 shared, one protected, one historical and 20 Enhanced identities separately.

## 4. Historical and migration execution

Use disposable development Ed25519 identities and existing Ledger/open_database, Client, signed_response, activation, P3 authority. Qualify source-bound v2 bundle verification, original schema/catalog/profile/key/time, original Git identity, missing Git objects, unsupported expressions, duplicate/conflicting associations, missing/mutated/substituted supporting bundle, cross-profile/source/event rejection, and historical admission without current privilege. Source-unbound v1 is blocked for migration; already-fenced historical recovery remains separate. Do not fabricate supporting evidence or waive independent review.

Qualify exact reviewed candidate, association set, signed review, durable local intent, ordered external transaction, terminal reconciliation, later checkpoint continuity and retry. Exercise before intent, after intent before import, during transaction, after external commit before acknowledgment, before terminal reconciliation, lineage write, later external transition before local readback, reviewed rotation and restart retry. Use existing test-only interruption seams, not production switches. Capture actual original predecessor, intent, fault point, local/external durable state, restart result, exact reconciliation/retry, authorization and cleanup. Do not edit journals to manufacture passing state.

Exercise stale/older and same-sequence conflicting checkpoint, divergent predecessor, wrong workspace, replayed approval/intent, missing required trust reference, local restore against separately retained checkpoint, historical evidence as current authority, later checkpoint and revocation. Exercise valid reviewed dual-signed rotation, wrong/missing signature/authority/review, replay, historical validity after revocation, no new authorization and origin continuity through rotation.

Existing exact CLI surfaces (only in already reviewed disposable environment, not normal repo state):
```bash
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-anchor-migration-candidate
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-anchor-history-associate \
  --historical-associations "$ASSOCIATIONS" --intent "associate-history:$ASSOCIATION_SET_DIGEST"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-anchor-migration-intent \
  --migration-review "$REVIEW" --intent "record-migration-intent:$REVIEW_DIGEST"
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-anchor-status
.venv/bin/python scripts/dev/lite/dev_storage_manager.py producer-anchor-reconcile \
  --intent "reconcile-anchor:$CHECKPOINT_DIGEST"
```

Populate shell variables from actual reviewed records using p.digest canonical semantics. Candidate may require associations first. Existing offline administrator commands:
```bash
.venv/bin/python scripts/dev/lite/dev_storage_anchor_service.py initialize \
  --state-dir "$ANCHOR_STATE" --workspace "$WORKSPACE" --intent "initialize-anchor:$WORKSPACE"
.venv/bin/python scripts/dev/lite/dev_storage_anchor_service.py migrate \
  --state-dir "$ANCHOR_STATE" --workspace "$WORKSPACE" --key-file "$DEVELOPMENT_KEY" \
  --migration-review "$REVIEW" --intent "migrate-reviewed-anchor:$REVIEW_DIGEST"
.venv/bin/python scripts/dev/lite/dev_storage_anchor_service.py authorize-rotation \
  --state-dir "$ANCHOR_STATE" --workspace "$WORKSPACE" --key-file "$DEVELOPMENT_KEY" \
  --rotation-review "$ROTATION_REVIEW" --intent "authorize-reviewed-rotation:$ROTATION_REVIEW_DIGEST"
.venv/bin/python scripts/dev/lite/dev_storage_anchor_service.py serve \
  --state-dir "$ANCHOR_STATE" --workspace "$WORKSPACE" --key-file "$DEVELOPMENT_KEY" \
  --socket "$ANCHOR_SOCKET" --client-uid "$REVIEWED_CLIENT_UID" --intent "serve-anchor:$WORKSPACE"
```

Requires already-authorized independent UID, private existing disposable state directory outside repo, 32-byte disposable development key file, pinned public key, reviewed client configuration, exact signed reviews, distinct client UID. No same-UID fallback or provisioning operational signer/service. If unavailable, qualify real disk/in-process signed exchange only and report independent transport blocked. Do not leave persistent background processes. Coordinate client/service protocol update; old responses fail closed. Retained independent checkpoint detects local restore; restoring every local trust reference and all state to the same snapshot is not reliably detectable by local journal.

## 5. Remaining bounded source gaps and C2 compatibility

C3-A source is partial. Target only real uncovered defects: (a) source-unbound original supporting artifact provenance, (b) complete original fixture/nested verifier semantics, (c) offline administrator import independent proof of local durable intent, (d) full adversarial later rotation/interruption matrix, (e) retained journal/review automated verification. Do not redesign, invent formats, expand scope or assume absent artifacts are available. Preserve mandatory independent historical review and external trust boundaries. If required proof/infrastructure unavailable, keep gate blocked. No C3 closure if any mandatory requirement unmet.

Original C2 qualification remains historically closed at original executable source. All 22 released reservations, historical 40 tests and 4 browser reporter regression, 59 total cases, 20 scopes, eight lanes, 39 Standard/20 Enhanced and eleven Q9 identities remain unchanged. Q8-003 is virtual proof, not physical. P3 execution authority retained. Targeted new-source compatibility regressions are required because the integration digest changes. New-source activation requires all exact-source cases for the applicable scope; do not transfer old signatures or waive mandatory requalification. Do not rerun all 22 merely to demonstrate historical closure. Keep Enhanced deferred/unqualified/fail-closed; do not execute 20 Enhanced cases.

## 6. Evidence, cleanup, closure and GitHub

For each executed case record exact requirement/case ID, executable HEAD/tree, actual command, elapsed time, result, evidence digest, observation, failure reason, recovery and cleanup state. Distinguish unit, integration, disposable disk, independent transport and operational qualification. Preserve unresolved evidence. Remove only marker-owned disposable paths after quiescence and terminal state review. No private evidence or keys in Git.

Assess separate gates: historical compatibility; supporting integrity; historical admission; ordered intent/import; durable reconciliation; later checkpoint; rollback/replay/conflict; trust rotation; interruption/recovery; Standard C2 compatibility; Enhanced separation; evidence completeness; independent operational trust. PASS only for actual executed qualified gates. Distinguish development qualification from required independent operational assurance; do not waive the latter or demand unrelated Enhanced infrastructure.

Commit necessary targeted corrections and sanitized reconciliation only, forward-only; push to same branch after verifying remote HEAD. Update existing PR #667 preserving history archive, existing sections and badges, draft/open/unmerged. No merge, release, tag or C4–C8. Final report: actual starting and final source/published identity; retained C2 evidence; historical compatibility; migration; later continuity; rollback; rotation; interruption; focused results; Standard/Enhanced; actual corrections; source and operational limitations; cleanup/residual state; gates; PR update; next-stage readiness. Stop after bounded C3 continuation.
