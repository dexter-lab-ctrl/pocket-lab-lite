"""Deterministic in-memory doubles only. No runtime adapter, credential or database path."""
from __future__ import annotations

from dataclasses import dataclass
import sqlite3

from assurance_invariants import SEEDS
from assurance_remote_cases import FIXTURES
from assurance_source import DIGEST, SHA, digest
from assurance_trace import require


@dataclass(frozen=True)
class Binding:
    version: int
    run: str
    commit: str
    tree: str
    intent: str
    scenario: str
    lane: str
    seed: int
    issued: int
    expires: int
    target: str = "fixture"
    role: str = "synthetic-member"
    purpose: str = "security.assurance"
    realm: str = "disposable-memory"

    def __post_init__(self):
        require(type(self.version) is int and self.version == 1 and self.seed in SEEDS)
        require(DIGEST.fullmatch(self.run) and DIGEST.fullmatch(self.intent)
                and SHA.fullmatch(self.commit) and SHA.fullmatch(self.tree))
        require(self.scenario in FIXTURES and self.lane == FIXTURES[self.scenario][0])
        require((self.target, self.role, self.purpose, self.realm) ==
                ("fixture", "synthetic-member", "security.assurance", "disposable-memory"))
        require(type(self.issued) is type(self.expires) is int and 0 <= self.issued < self.expires
                <= self.issued + 300 and self.expires < 2**53)

    @property
    def key(self):
        return digest(vars(self))


def assertion(positive, denied, before, after):
    if positive is False or denied is False:
        return "FAIL"
    if positive is not True or denied is not True or before is None or after is None:
        return "PARTIAL"
    require(DIGEST.fullmatch(before) and DIGEST.fullmatch(after))
    return "PASS" if before == after else "FAIL"


class Realm:
    """An instance owns one typed scope and at most one object. No grant is deserialized."""
    def __init__(self, scope):
        require(type(scope) is Binding)
        self.scope = scope
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE objects (id TEXT PRIMARY KEY, holder TEXT, generation INTEGER)")
        self.state = "PROPOSED"
        self.revoked = False
        self.created = False
        self.last = scope.issued
        self.proof = None

    def _check(self, scope, now):
        require(scope is self.scope and not self.revoked and type(now) is int and self.last <= now)
        if now >= scope.expires:
            self.revoke(scope)
            raise ValueError("FIXTURE_EXPIRED")
        self.last = now

    def _read(self):
        return self.db.execute("SELECT holder,generation FROM objects WHERE id=?",
                               (self.scope.key,)).fetchone()

    def _projection(self):
        row = self._read()
        require(row and row[0] == self.scope.run)
        return digest([self.scope.key, *row])

    def prepare(self, scope, now):
        self._check(scope, now)
        require(self.state == "PROPOSED")
        if self._read() is not None:
            self.state = "BLOCKED"
            raise ValueError("FIXTURE_CONFLICT")
        try:
            with self.db:
                self.db.execute("INSERT INTO objects VALUES(?,?,0)", (scope.key, scope.run))
            self.created = True
            self.state = "PREPARED"
            self.baseline = self._projection()
        except BaseException:
            self.state = "RECOVERY_REQUIRED"
            raise

    def _apply(self, actor, instant, expected):
        # Fixed one-object model of ownership, expiry and optimistic generation checks.
        if self.revoked or instant < self.scope.issued or instant >= self.scope.expires:
            return False
        with self.db:
            cursor = self.db.execute(
                "UPDATE objects SET generation=generation+1 WHERE id=? AND holder=? AND generation=?",
                (self.scope.key, actor, expected))
            return cursor.rowcount == 1

    def _visible(self, actor):
        return self.db.execute("SELECT generation FROM objects WHERE id=? AND holder=?",
                               (self.scope.key, actor)).fetchone() is not None

    def exercise(self, scope, now):
        self._check(scope, now)
        require(self.state == "PREPARED")
        self.state = "EXECUTING"
        try:
            require(self._projection() == self.baseline)
            mode = FIXTURES[scope.scenario][1]
            actor = scope.run
            foreign = digest(["other", scope.run])
            if mode == "scoped-read":
                positive = self._visible(actor) and self._read() == (actor, 0)
                before = self._projection()
                denied = not self._visible(foreign)
            else:
                binding_ok = True
                if mode == "one-use":
                    binding_ok = not self._apply(foreign, now, 0) and self._projection() == self.baseline
                positive = binding_ok and self._apply(actor, now, 0) and self._read() == (actor, 1)
                before = self._projection()
                if mode == "expiry":
                    denied = not self._apply(actor, scope.expires, 1)
                elif mode == "newer-write":
                    with self.db:
                        denied = self.db.execute(
                            "UPDATE objects SET generation=0 WHERE id=? AND holder=? AND generation=0",
                            (scope.key, actor)).rowcount == 0
                else:
                    require(mode in ("one-use", "one-effect"))
                    denied = not self._apply(actor, now, 0)
            after = self._projection()
            self.proof = dict(baseline=self.baseline, before=before, after=after,
                              positive=positive, denied=denied,
                              outcome=assertion(positive, denied, before, after))
            self.state = "TERMINAL"
            return dict(self.proof)
        except BaseException:
            self.state = "RECOVERY_REQUIRED"
            raise

    def revoke(self, scope):
        require(scope is self.scope)
        self.revoked = True
        if self.state in ("PREPARED", "EXECUTING"):
            self.state = "RECOVERY_REQUIRED"

    def close(self, scope):
        require(scope is self.scope)
        if self.state == "CLOSED":
            return self.cleanup
        require(self.created and self.state in ("TERMINAL", "RECOVERY_REQUIRED"))
        self.revoked = True
        self.state = "RECOVERY_REQUIRED"
        # A failed or ambiguous action needs the original owner. Never infer an expected
        # generation from an unrelated row or treat missing state as verified cleanup.
        expected = self.proof["after"] if self.proof else self.baseline
        require(self._projection() == expected)
        with self.db:
            removed = self.db.execute("DELETE FROM objects WHERE id=? AND holder=? AND generation=?",
                                      (scope.key, scope.run, self._read()[1]))
            require(removed.rowcount == 1 and self._read() is None)
        self.cleanup = digest([scope.key, expected, "absent"])
        self.state = "CLOSED"
        return self.cleanup
