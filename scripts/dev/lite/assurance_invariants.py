"""Bounded fixture observations. No test dispatch, persistent storage or live targets."""
from contextlib import contextmanager
from random import Random
from time import monotonic
from uuid import uuid4

from assurance_catalog import ROOT
from assurance_results import records
from assurance_source import canonical, digest, resolve, read, ERRORS
from assurance_trace import Scope, capture, observe, require, snapshot

# Rule, existing implementation owner, primary exercising consumer.
INVARIANTS = {
    "INV-01": ("Denied requests create no successful session", "pocket-lab-final-structure/runtime/api_fastapi/routers/harness.py", "tests/backend/test_lite_harness.py"),
    "INV-02": ("Duplicate delivery cannot multiply an acknowledged effect", "pocket-lab-final-structure/runtime/api_fastapi/services/nats_bus.py", "tests/backend/test_lite_command_attention_audit_idempotency.py"),
    "INV-03": ("Expired or revoked permission cannot open work", "pocket-lab-final-structure/runtime/api_fastapi/services/lite_harness.py", "tests/backend/test_lite_harness.py"),
    "INV-04": ("Unknown review eligibility cannot grant activation", "src/lite/components/TrustedLifecyclePanel.jsx", "src/lite/components/TrustedLifecyclePanel.test.jsx"),
    "INV-05": ("Preserve writes newer than the promoted database", "scripts/dev/lite/backend_runtime_promotion.py", "tests/backend/test_lite_backend_runtime_promotion.py"),
    "INV-06": ("A failed migration cannot publish a partial receipt", "pocket-lab-final-structure/runtime/api_fastapi/db/migrations.py", "tests/backend/test_lite_sqlite_migrations.py"),
    "INV-07": ("Diagnostics cannot replace reservation or coordination", "scripts/dev/lite/assurance_contract.py", "tests/dev/test_assurance_contract.py"),
    "INV-08": ("Attempts and evidence identities remain distinct", "scripts/dev/lite/assurance_results.py", "tests/dev/test_assurance_invariants.py"),
    "INV-09": ("Synthetic metadata grants no additional capability", "security/policies/opa/pocketlab/pocketlab.rego", "security/policies/opa/pocketlab/harness_test.rego"),
    "INV-10": ("Publish sanitized projections only", "scripts/docs/assurance_reference.py", "tests/docs/test_assurance_reference.py"),
}
SEEDS = (682, 683, 1701)
GENERATOR = "bounded-prefix/v1"


def sequence(seed, choices, prefix=()):
    require(seed in SEEDS and choices and len(choices) <= 12 and len(prefix) <= 8)
    rng = Random(seed)
    return tuple(prefix) + tuple(rng.choice(choices) for _ in range(12))


@contextmanager
def example(rule, seed, steps, record_property, *, owner="invariants"):
    """Stop on the first failing prefix. No rerun or shrinking of a mutation."""
    require(rule in INVARIANTS and seed in SEEDS and 0 < len(steps) <= 20)
    require(all(type(i) is int and 0 <= i < 32 for i in steps))
    _, provider, test = INVARIANTS[rule]
    try:
        commit, tree = resolve(ROOT, "HEAD")
        definition = digest([digest(read(ROOT, p)) for p in (
            provider, test, "scripts/dev/lite/assurance_invariants.py", "contracts/assurance/trace.schema.json")])
    except ERRORS:
        commit = tree = definition = None
    case = digest([owner, rule, seed, steps])
    scope = Scope(uuid4().hex[:24], case, 1, owner, "fixture", commit, tree, digest([case, definition]))
    started = monotonic()
    prefix = []

    def transitions():
        for step in steps:
            require(monotonic() - started < 15)
            prefix.append(step)
            yield step

    with capture(scope):
        observe(scope, "runner", case=case, elapsed=True)
        error = None
        try:
            yield scope, transitions()
            require(len(prefix) == len(steps))
        except BaseException as exc:
            error = exc
            raise
        finally:
            try:
                failed = error is not None
                status = "FAIL" if failed else "PASS"
                observe(scope, "assertion", status, case=case, reason="ASSERTION", elapsed=True)
                timeline = snapshot(interrupted=isinstance(error, KeyboardInterrupt))
                result = records(owner, case, status, reason="AssertionError" if isinstance(error, AssertionError)
                                 else None, trace=timeline["identity"] if timeline else None,
                                 duration=(monotonic() - started) * 1000, detail=definition)
                info = dict(generator=GENERATOR, rule=rule, seed=seed, steps=list(steps),
                            failing_prefix=prefix if failed else [], definition=definition,
                            scope=vars(scope), result=result, execution_authorization=False)
                record_property("pocketlab.assurance", canonical(info).decode())
                if timeline is not None and len(canonical(timeline)) <= 120_000:
                    record_property("pocketlab.timeline", canonical(timeline).decode())
                if error is not None and hasattr(error, "add_note"):
                    error.add_note(canonical(info).decode())
            except Exception:
                if error is None:
                    raise
