"""Pure in-memory security controls. No service, authority or real application state."""
from dataclasses import replace
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
from assurance_controls import definitions
from assurance_invariants import example
from assurance_remote_cases import FIXTURES, PACKS, coverage
from assurance_remote_fixture import Binding, Realm, assertion
from assurance_source import digest
from assurance_trace import observe


def sample(name="authorization-resource-boundary"):
    return Binding(1, digest("run"), "a" * 40, "b" * 40, digest("intent"),
                   name, FIXTURES[name][0], 683, 20, 50)


@pytest.mark.parametrize("name", FIXTURES)
def test_positive_negative_terminal_and_owned_disposal(name, record_property):
    scope = sample(name)
    realm = Realm(scope)
    try:
        with example(FIXTURES[name][2], scope.seed, [0, 1, 2], record_property) as (trace, steps):
            for step in steps():
                if step == 0:
                    realm.prepare(scope, 20)
                elif step == 1:
                    proof = realm.exercise(scope, 21)
                    assert proof["positive"] and proof["denied"] and proof["outcome"] == "PASS"
                    assert proof["before"] == proof["after"]
                    assert observe(trace, "projection", generation=proof["after"])
                else:
                    assert realm.close(scope) == realm.close(scope)
                    assert realm.revoked and realm.state == "CLOSED" and realm._read() is None
                    assert observe(trace, "cleanup", "PASS", case=trace.case)
    finally:
        realm.db.close()


@pytest.mark.parametrize("field,value", [
    ("target", "termux"), ("realm", "shared"), ("role", "owner"), ("version", 2),
    ("scenario", "custom"), ("purpose", "other"), ("expires", 500), ("lane", "S6")])
def test_no_live_or_unbounded_bindings(field, value):
    with pytest.raises(ValueError):
        replace(sample(), **{field: value})


def test_expired_revoked_foreign_and_reconstituted_scope():
    scope = sample()
    realm = Realm(scope)
    try:
        with pytest.raises(ValueError):
            realm.prepare(scope, 19)
        realm.prepare(scope, 21)
        for other in (replace(scope), replace(scope, run=digest("other")),
                      replace(scope, commit="c" * 40), replace(scope, intent=digest("other"))):
            with pytest.raises(ValueError):
                realm.exercise(other, 22)
            with pytest.raises(ValueError):
                realm.close(other)
        with pytest.raises(ValueError):
            realm.exercise(scope, scope.expires)
        realm.revoke(scope)
        with pytest.raises(ValueError):
            realm.exercise(scope, 23)
        assert realm.state == "RECOVERY_REQUIRED" and realm.close(scope)
    finally:
        realm.db.close()


def test_preexisting_and_ambiguous_objects_are_kept(monkeypatch):
    scope = sample()
    realm = Realm(scope)
    try:
        realm.db.execute("INSERT INTO objects VALUES(?,?,0)", (scope.key, "other"))
        with pytest.raises(ValueError):
            realm.prepare(scope, 21)
        with pytest.raises(ValueError):
            realm.close(scope)
        assert realm._read() == ("other", 0)
    finally:
        realm.db.close()
    realm = Realm(scope)
    try:
        realm.prepare(scope, 20)
        realm.exercise(scope, 21)
        realm.db.execute("UPDATE objects SET generation=4")
        with pytest.raises(ValueError):
            realm.close(scope)
        assert realm.state == "RECOVERY_REQUIRED" and realm._read()[1] == 4
    finally:
        realm.db.close()


def test_interrupt_after_committed_write_preserves_generation(monkeypatch):
    scope = sample("nats-command-replay-integrity")
    realm = Realm(scope)
    try:
        realm.prepare(scope, 20)
        apply = realm._apply
        def interrupted(*args):
            apply(*args)
            raise KeyboardInterrupt
        monkeypatch.setattr(realm, "_apply", interrupted)
        with pytest.raises(KeyboardInterrupt):
            realm.exercise(scope, 21)
        with pytest.raises(ValueError):
            realm.exercise(scope, 22)
        with pytest.raises(ValueError):
            realm.close(scope)
        assert realm.state == "RECOVERY_REQUIRED" and realm._read()[1] == 1
    finally:
        realm.db.close()


def test_control_or_readback_cannot_be_skipped():
    p = digest(0)
    assert assertion(None, True, p, p) == assertion(True, True, p, None) == "PARTIAL"
    assert assertion(False, True, p, p) == assertion(True, False, p, p) == "FAIL"
    assert assertion(True, True, p, digest(1)) == "FAIL"


def test_complete_inventory_and_perspective_limits():
    reg = definitions(ROOT)
    packs, names = set(), set()
    for suite in reg["suites"]:
        rows = coverage(reg, suite)
        assert len(rows) == len({r["id"] for r in rows})
        packs.update(r["pack"] for r in rows)
        names.update(r["id"] for r in rows)
        for row in rows:
            assert row["safety"] in {"PASSIVE", "SAFE_ACTIVE"}
            for lane, tools in row["tools"].items():
                for tool in tools:
                    spec = reg["tools"][tool]
                    if lane == "S1":
                        assert spec["execution_lane"] == "dev_pc_static"
                    if lane == "S2":
                        assert "caddy" in spec["fixed_target"]
                    assert lane not in {"S4", "S6"}
    assert names == reg["scenarios"].keys() and packs == PACKS.keys()
    for bad in (("smoke", "S3", "tls-identity-drift"), ("deep", "S2", "policy-readiness"),
                ("standard", "S1", "unknown")):
        with pytest.raises(ValueError):
            coverage(reg, *bad)
