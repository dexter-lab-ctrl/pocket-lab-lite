# Increment E: release readiness and continuous qualification

Increment E adds a read-only readiness projection to the existing assurance
harness. It joins the current candidate identity, change-impact plan, lane and
hosted-CI obligations, supported evidence receipts, security/lifecycle gaps,
and storage observations into one bounded report. It does not replace any
producer, release, signing, approval, recovery, device, or deployment owner.

## First five minutes

Use a clean checkout and the project-managed Task entry points:

```bash
task lite:dev:assurance:readiness -- --base main --candidate HEAD --intent qualification
task lite:dev:assurance:readiness:explain -- --base main --candidate HEAD --intent qualification --details
task lite:dev:assurance:readiness:checklist -- --base main --candidate HEAD --intent release
```

For machine-readable output:

```bash
task lite:dev:assurance:readiness -- --base main --candidate HEAD --intent release --format json
```

To consume one real authenticated GitHub Actions observation, select the run
explicitly. This is the only readiness path that requests network access:

```bash
task lite:dev:assurance:readiness -- \
  --base main --candidate HEAD --intent qualification \
  --ci-run RUN_ID --format json
```

The authenticated reader binds the run, attempts, required steps and receipt
artifact to the actual workflow revision and Git tree. A verified synthetic
merge can satisfy the integration view only. The isolated job checks out the PR
head. On push to main each job must prove its actual checkout against the new
commit. Missing history, expired artifacts and unavailable API access remain
visible. A badge alone cannot establish a checkout.

Choose up to six distinct fixed owners alongside one optional CI run.

```bash
task lite:dev:assurance:readiness -- --base main --candidate HEAD \
  --intent qualification --owner lanes:current --owner isolated:RUN_ID --format json
```

See [exact lane receipts](qualification-receipts.md) for the selector inventory,
private custody, producer opt-in, publisher limitations and independent Q0–Q7
runbook. Legacy reports without the original binding cannot qualify a new lane.

The report binds its decision to exact base and candidate commits and trees,
the current clean-checkout state, plan/catalog/policy/schema fingerprints and
the declared intent. `READY FOR SCOPED OWNER REVIEW` means only that the named
scope has the required evidence. It never means that a release is published,
signed, promoted, activated, deployed, or authorized.

## Status and evidence semantics

Each obligation retains its applicability, owner, target, profile, original
outcome, attempt history, freshness, compatibility, cleanup disposition and
next safe action. Collection records the selected source, owner, authentication
mode, exact source identity and bounded lookup errors. Missing, stale, incompatible, partial, environment-partial,
deferred and review-only observations remain distinct. A retry can establish
its own scope but cannot erase an earlier failed attempt. A fixture receipt is
labelled `fixture`; it is not native, hosted, physical, production or signed
evidence.

The `development` intent is a source-only Dev/Test review. `qualification`
requires the current dynamic lane and hosted-job set for the bounded Dev-PC
scope. `release` additionally keeps artifact, SBOM, provenance, trusted
lifecycle, security, native/performance and independent Owner obligations
blocking until their owning contracts provide compatible evidence.

## Bounded comparison and export

`--export` writes one new, digest-addressed convenience report below the
existing private Codex report root. It does not overwrite authoritative
evidence or create policy/state. Compare two exported IDs with:

```bash
task lite:dev:assurance:readiness:compare -- \
  --baseline-run REPORT_ID --run REPORT_ID --format json
```

Comparison is accepted only for compatible intent, scope, base, tree, catalog,
policy, schema and CI identities. Results are limited to newly blocking,
still blocking, resolved with evidence, now stale and applicability-changed
obligations. There is no automatic carry-forward, retry, gate waiver or task
dispatch.

## Qualification boundary

The focused regression route is:

```bash
task lite:dev:assurance:readiness:regression
```

It uses deterministic synthetic receipts to prove identity binding, mandatory
obligation closure, attempt preservation, artifact separation, security
fail-closed behavior, native/lifecycle deferral, comparison and no-authority
semantics. The fixtures are explicit test evidence only. They do not prove a
real artifact, hosted CI run, Android/ARM64 observation, physical performance
pair, trusted lifecycle completion or product release readiness.

The focused continuation tests also exercise the public collection path with
deterministic API doubles: exact candidate CI is accepted, synthetic merge
checkouts are limited to integration review, missing positive-proof fields fail closed and final
artifact normalization drives the aggregate, blocker and checklist views from
one obligation set. A real `--ci-run` observation is optional and remains
read-only; lookup failure never accepts copied status JSON.

When a report is incomplete, follow its ordered checklist and the linked
existing owner route. Do not paste report text into a shell, treat a badge as a
receipt, read an arbitrary path, contact a device, refresh a scanner, run a
release, or clear a storage reservation to make the report green.
