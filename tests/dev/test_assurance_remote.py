"""Offline console, scoped evidence and controller compatibility. No live admission."""
from copy import deepcopy
import json
from pathlib import Path
import socket
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance as cli
import assurance_controls as controls
import assurance_remote as remote
import assurance_remote_evidence as evidence
import assurance_remote_view as views
import assurance_remote_fixture as fx
from assurance_source import canonical, digest, read
import security_assurance_runtime_tunnel as transport

# Use the original M08 synthetic bundle and selector paths.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_assurance_security import COMMIT, TREE, RUN, DEV, registry, sample

SOURCE = dict(candidate_commit=COMMIT, candidate_tree=TREE, base_commit="b"*40, base_tree="d"*40,
              checkout="MATCH", workspace_state="CLEAN")
CASE = "authorization-resource-boundary"


def plan():
    body = dict(intent="qualification", execution_authorization=False, source=SOURCE,
                lanes=[dict(id="registry", disposition="mandatory")], uncertainties=[])
    return dict(body, plan_id=digest(body))


def proposal(registry):
    return remote.intent(ROOT, plan(), registry, "standard", "S4", [CASE])


@pytest.mark.parametrize("field,bad", [
    ("schema_version", "future"), ("tree", "b"*40), ("commit", "a"*39), ("purpose", "other"),
    ("approval", "owner"), ("execution_authorization", True), ("extra", 1), ("seconds", 9999),
    ("registry", "0"*64), ("policy_source", "f"*64), ("scenarios", [CASE, CASE])])
def test_exact_comparison_rejects_relabelled_scope(registry, field, bad):
    original = proposal(registry)
    forged = dict(original, **{field: bad})
    forged["intent_id"] = digest({k: v for k, v in forged.items() if k != "intent_id"})
    with pytest.raises(ValueError):
        remote.reconcile(ROOT, forged, plan(), registry, "standard", "S4", [CASE])
    assert remote.reconcile(ROOT, original, plan(), registry, "standard", "S4", [CASE]) == original


def test_unrelated_perspective_and_unsupported_authority(registry):
    for lane in ("S1", "arbitrary"):
        with pytest.raises(ValueError):
            remote.intent(ROOT, plan(), registry, "standard", lane, [CASE])
    altered = deepcopy(registry)
    altered["suites"]["standard"]["allowed_safety_classes"].append("CONTROLLED")
    with pytest.raises(ValueError):
        proposal(altered)
    with pytest.raises(ValueError):
        remote.controller_binding(ROOT, proposal(registry), {}, {})


def capacity():
    return dict(status="VERIFIED", accounting="CURRENT", producer="qualification-controller",
                physical="VERIFIED", boundaries=[dict(boundary="physical", free_bytes=120, reserve_bytes=10),
                dict(boundary="filesystem", free_bytes=150, free_inodes=20, reserve_bytes=10, reserve_inodes=2)],
                reservation="none", peak_bytes=100, peak_inodes=10, reasons=[])


def test_guest_and_host_are_independent_and_no_permission():
    cap = capacity()
    assert remote.resource_gaps(cap, "wsl2") == ["CLAIM_UNPROVEN"]
    for change in (dict(boundaries=cap["boundaries"][:1]), dict(peak_inodes=None), dict(boundaries=[]), dict(reservation="active"),
                   dict(physical="UNKNOWN"), dict(accounting="INCOMPLETE"), dict(peak_bytes=None)):
        assert "CAPACITY_UNPROVEN" in remote.resource_gaps(dict(cap, **change), "wsl2")


@pytest.mark.parametrize("fmt", ["text", "json", "rich"])
@pytest.mark.parametrize("command", views.COMMANDS)
def test_local_read_only(command, fmt, capsys, monkeypatch, registry):
    def forbidden(*args, **kwargs):
        pytest.fail("dispatch or external observation")
    monkeypatch.setattr(transport, "discover_runtime_facts", forbidden)
    monkeypatch.setattr(transport, "fixed_runtime_tunnel", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(fx.Realm, "prepare", forbidden)
    monkeypatch.setattr(views, "workspace", lambda *args: SOURCE)
    monkeypatch.setattr(views, "build", lambda *args: plan())
    monkeypatch.setattr(views, "capacity", lambda *args: capacity())
    monkeypatch.setattr(views, "doctor", lambda *args: dict(checks=[]))
    monkeypatch.setattr(views, "definitions", lambda *args: registry)
    monkeypatch.setenv("NO_COLOR", "1")
    assert cli.main([command, "--options=--format " + fmt + " --suite deep"]) == 0
    output = capsys.readouterr().out
    if fmt == "json":
        result = json.loads(output)
        assert not result["connection_observed"] and not result["execution_authorization"]
        assert result["evidence"] is None and "CLAIM_UNPROVEN" in result["reasons"]
        assert all(not r["authorized"] and not r["qualified"] for r in result["lanes"])
        if command == "remote:plan":
            assert {p["perspective"]["id"] for p in result["intents"]} == remote.PERSPECTIVES.keys()
            assert result["obligations"] == ["registry"]
    else:
        assert "NOT AUTHORIZED" in output and "\x1b" not in output


@pytest.mark.parametrize("args", [
    ["--target", "other"], ["--tool", "unknown"], ["--scope", "admin"], ["--perspective", "S7"],
    ["--suite", "standard", "--suite", "deep"], ["--report", "controller"], ["--review"]])
def test_selector_closed(args):
    with pytest.raises(SystemExit) as exc:
        cli.options(["remote:plan", *args])
    assert exc.value.code == 2


def bind(registry, sample, monkeypatch):
    parent, data = sample
    parent["runtime"].update(runtime_id="sensitive-runtime-name", preflight_status="ready")
    pin = data["toolchain"]["source_v1"]
    pin.update(adapter=digest(read(ROOT, "scripts/dev/lite/security_assurance_toolchain.py")),
               rules=digest(read(ROOT, "security/assurance/semgrep-rules.yml")))
    lease = dict(version=1, run=digest([DEV, "standard", pin, registry["hashes"],
                                         [RUN, parent["runtime"]["runtime_id"]]]),
                 route=transport.suite_route(registry["tools"], "standard"), lease=digest("lease"),
                 seconds=registry["suites"]["standard"]["maximum_seconds"],
                 http=False, continuity="OBSERVED", cleanup="CLOSED")
    data["runtime_tunnel"] = dict(sanitized=True, status="READY", lease_v1=lease,
                                  created_by_harness=True, raw_addresses_persisted_in_assurance_evidence=False)
    def read_parent(*args):
        parent["toolchain_suites"]["standard"]["members_sha256_v1"] = digest(data)
        return canonical(parent)
    monkeypatch.setattr(evidence, "read_owned", read_parent)
    monkeypatch.setattr(evidence, "bundle", lambda *args, **kwargs: (data, digest(data)))
    return lease


def test_current_receipt_never_establishes_effect_or_authority(registry, sample, monkeypatch):
    lease = bind(registry, sample, monkeypatch)
    report = evidence.security(ROOT, registry, SOURCE, RUN, "standard")
    assert report["transport"]["state"] == "OBSERVED" and report["original_attempt"] is None
    assert report["assessment"] == "NOT_ASSESSED" and not report["verified"]
    assert "sensitive-runtime-name" not in str(report) and "private-canary" not in str(report)
    lease.update(cleanup="PENDING")
    assert "RECOVERY_REQUIRED" in evidence.security(ROOT, registry, SOURCE, RUN, "standard")["limitations"]
    del sample[1]["runtime_tunnel"]["lease_v1"]
    assert evidence.security(ROOT, registry, SOURCE, RUN, "standard")["transport"]["state"] == "UNBOUND"


@pytest.mark.parametrize("key,value", [("run", digest("other")), ("http", True), ("seconds", 0),
                                       ("version", 9), ("route", "unknown"), ("extra", "opaque")])
def test_foreign_lease_or_stale_source_rejected(registry, sample, monkeypatch, key, value):
    lease = bind(registry, sample, monkeypatch)
    lease[key] = value
    with pytest.raises(ValueError):
        evidence.security(ROOT, registry, SOURCE, RUN, "standard")
    with pytest.raises(ValueError):
        evidence.security(ROOT, registry, dict(SOURCE, candidate_tree="f"*40), RUN, "standard")


def test_full_fixture_attempts_preserve_failure_and_cleanup(registry, monkeypatch):
    value = proposal(registry)
    attempts = []
    for number in (1, 2):
        binding = fx.Binding(1, digest("fixture-run"), COMMIT, TREE, value["intent_id"], CASE,
                             "S4", 682, number, number + 10)
        realm = fx.Realm(binding)
        try:
            realm.prepare(binding, number)
            if number == 1:
                with monkeypatch.context() as patch:
                    patch.setattr(realm, "_visible", lambda actor: True)
                    realm.exercise(binding, number)
                    realm.close(binding)
                    attempts.append(evidence.fixture_attempt(value, realm, number))
            else:
                realm.exercise(binding, number)
                realm.close(binding)
                attempts.append(evidence.fixture_attempt(value, realm, number))
        finally:
            realm.db.close()
    series = evidence.series(attempts)
    assert series["original"]["native"] == "FAIL" and series["retained_failure"]
    assert series["retries"][0]["native"] == "PASS" and not series["native_qualified"]
    for invalid in (attempts[::-1], attempts * 5, attempts[1:]):
        with pytest.raises(ValueError):
            evidence.series(invalid)


def test_signed_scope_change_stops_subsequent_children():
    import security_assurance as owner
    original = dict(runtime_id="synthetic", revision=COMMIT, registry_hashes={
        k: digest(k) for k in ("tools", "scenarios", "suites")})
    observed = dict(original, suite_id="standard", status="ready", sanitized=True, checks={
        k: {"ok": True} for k in ("qualification_environment", "api_ready", "worker_process", "resource_guard")})
    owner._check_external_scope(original, observed, "standard")
    for change in (dict(runtime_id="other"), dict(status="blocked"), dict(revision=TREE),
                   dict(registry_hashes={}), dict(suite_id="deep"), dict(checks={}), dict(sanitized=False)):
        with pytest.raises(RuntimeError):
            owner._check_external_scope(original, dict(observed, **change), "standard")
    assert owner._external_outcome("FAIL", "PARTIAL") == "FAIL"
    assert owner._external_outcome("PARTIAL", "PASS") == "PARTIAL"
    assert owner._external_outcome("PASS", "BLOCKED") == "PARTIAL"
