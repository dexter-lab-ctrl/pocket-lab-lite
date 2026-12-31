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


def test_advanced_progression_respects_all_required_views(registry):
    from assurance_remote_cases import PACKS, progression, coverage
    cases = {}
    for suite in registry["suites"]:
        current = progression(registry, coverage(registry, suite))
        assert not current["execution_authorization"] and not current["independently_accepted"]
        cases.update(current["cases"])
    assert cases.keys() == registry["scenarios"].keys()
    assert {r["pack"] for r in cases.values()} == PACKS.keys()
    assert all(not row["assessed"] for row in cases.values())
    assert cases[CASE]["native"] == "OWNER_ONLY_DEFERRED"
    assert cases["restore-transaction-integrity"]["native"] == "ISOLATED_ONLY"
    filtered = progression(registry, coverage(registry, "standard", "S2", CASE))["cases"][CASE]
    assert filtered["required"] == ["S2", "S4"] and filtered["levels"] == ["L1", "L2"]
    assert filtered["memory"] == "scoped-read"
    assert filtered["owners"] == {"S2": "browser", "S4": "domain"}
    assert filtered["expected"] == ("approval_read_forbidden", "unchanged")
    assert all(any(row["product"] and row["pack"] == pack for row in cases.values()) for pack in PACKS)
    for row in cases.values():
        product = row["product"]
        if product:
            assert ("def " + product["symbol"] + "(").encode() in read(ROOT, product["path"])


def test_advanced_observations_are_read_only_and_scope_bound(registry, sample, monkeypatch):
    lease = bind(registry, sample, monkeypatch)
    item = sample[0]["toolchain_suites"]["standard"]
    prepared = {key: digest(key) for key in ("identity", "artifact", "policy", "processes")}
    before = dict(suite="standard", facts=dict.fromkeys(evidence.FACTS, True), prepared=prepared,
                  storage_known=None, memory_known=True, opa_ready=True)
    item.update(scope_v1="OBSERVED", observations_v1=dict(before=before, after=deepcopy(before)))

    def readback(parent_id=RUN):
        parent = sample[0]
        pair = item["observations_v1"]
        pair["binding"] = digest([parent_id, item["qualification_id"], "standard", parent["runtime"],
                                  parent["registry_hashes"], digest(sample[1]), item["scope_v1"],
                                  pair["before"], pair["after"]])
        return evidence.security(ROOT, registry, SOURCE, RUN, "standard")

    with pytest.raises(ValueError):
        readback("foreign-run")
    report = readback()
    assert report["observations"]["physical_device"] is None
    assert not report["qualified"] and report["assessment"] == "NOT_ASSESSED"
    assert report["observations"]["before"]["storage_known"] is None
    for change in (dict(suite="deep"), dict(extra=True), dict(prepared=dict(prepared, artifact=digest("other"))),
                   dict(facts=dict(before["facts"], worker_process=False)), dict(prepared=None)):
        item["observations_v1"]["after"] = dict(before, **change)
        with pytest.raises(ValueError):
            readback()
    item["observations_v1"]["after"] = None
    item["scope_v1"] = "INCOMPLETE"
    assert readback()["runtime_artifact"] is None
    item["observations_v1"]["after"] = deepcopy(before)
    lease["continuity"] = "LOST"
    assert not readback()["observations"]["prepared_pair"]


@pytest.mark.parametrize("key", ["identity", "target", "route", "owner"])
def test_advanced_lane_role_route_and_owner_are_not_selectable(registry, key):
    proposal_row = proposal(registry)
    proposal_row["perspective"][key] = "unrelated"
    proposal_row["intent_id"] = digest({k: v for k, v in proposal_row.items() if k != "intent_id"})
    with pytest.raises(ValueError):
        remote.reconcile(ROOT, proposal_row, plan(), registry, "standard", "S4", [CASE])


def product_marker(run="a" * 24):
    from assurance_remote_cases import product_definition, product_link
    link = product_link(CASE)
    definition = product_definition(ROOT, CASE)
    case = digest([CASE, definition, run])
    scope = evidence.Scope(run, case, 1, "fixture", "fixture", COMMIT, TREE, digest([case, definition]))
    item = dict(version=1, scenario=CASE, scope=vars(scope), definition=definition,
                clean=True, resource=digest("owned"), baseline=digest("before"),
                positive=True, before=digest("before"), control="approval_read_forbidden",
                after=digest("before"), terminal="PASS", cleanup="PASS", trace=None)
    with evidence.capture(scope, ("runner", "assertion", "cleanup")):
        evidence.observe(scope, "runner", case=case)
        evidence.observe(scope, "assertion", "PASS", case=case, expected=item["before"], observed=item["after"])
        evidence.observe(scope, "cleanup", "PASS", case=case)
        item["trace"] = evidence.snapshot()
    return link["path"][:-3].replace("/", "."), link["symbol"], item


@pytest.mark.parametrize("change", [dict(positive=None), dict(control=None), dict(after=None),
                                   dict(trace=None), dict(after=digest("new")), dict(cleanup="UNKNOWN")])
def test_advanced_partial_product_proof(change):
    module, symbol, item = product_marker()
    def result(verdict):
        return evidence.product_observation(ROOT, SOURCE, module, symbol, verdict, dict(item, receipt=digest(item)))
    assert result("PASS")["status"] == "OBSERVED"
    assert result("ERROR")["status"] == "FAIL"
    item.update(change)
    assert result("PASS")["status"] == "PARTIAL"
    item.update(terminal="INTERRUPTED")
    assert result("PASS")["status"] == "INTERRUPTED"
    item["scope"]["tree"] = "1" * 40
    with pytest.raises(ValueError):
        result("PASS")


def test_advanced_product_xml_retains_initial_failure(monkeypatch):
    from xml.etree import ElementTree as ET
    suite = ET.Element("testsuite")
    for i in range(2):
        module, symbol, item = product_marker(("b" if i == 0 else "a") * 24)
        node = ET.SubElement(suite, "testcase", classname=module, name=symbol)
        if i == 0:
            ET.SubElement(node, "failure").text = "private-canary"
        ET.SubElement(ET.SubElement(node, "properties"), "property", name="pocketlab.product",
                      value=canonical(dict(item, receipt=digest(item))).decode())
    raw = ET.tostring(suite)
    monkeypatch.setattr(evidence, "read_owned", lambda *a: raw)
    report = evidence.products(ROOT, SOURCE, digest(raw))
    assert report["status"] == "FAIL" and report["qualified"] is False
    assert [i["status"] for i in report["observations"]] == ["FAIL", "OBSERVED"]
    assert report["original_failure"] and report["missing"]
    first = report["observations"][0]
    assert first["trace_linked"] and first["invariant"] == "INV-01"
    assert first["related_requirements"] and first["assessment"] == "NOT_ASSESSED"
    assert "private-canary" not in str(report)
    with pytest.raises(ValueError):
        evidence.products(ROOT, SOURCE, digest("different"))


def test_product_trace_rejects_unrelated_scope():
    module, symbol, item = product_marker()
    item["trace"] = product_marker("d" * 24)[2]["trace"]
    with pytest.raises(ValueError):
        evidence.product_observation(ROOT, SOURCE, module, symbol, "PASS", dict(item, receipt=digest(item)))


def test_advanced_preflight_manifest_round_trip(tmp_path, monkeypatch):
    import security_assurance as owner

    monkeypatch.setattr(owner, "UNIFIED_EVIDENCE_ROOT", tmp_path)
    preflight = dict(revision=COMMIT, runtime_id="private-fixture", status="ready",
                     registry_hashes={k: digest(k) for k in ("tools", "scenarios", "suites")},
                     checks={k: {"ok": True} for k in evidence.FACTS})
    preflight["checks"]["opa"] = {"status": "ready"}
    preflight["prepared_identity_v1"] = {k: digest(k) for k in ("identity", "artifact", "policy", "processes")}
    point = owner._retained_scope(preflight, "standard")
    suite = dict(qualification_id=DEV, status="PASS", members_sha256_v1=digest("members"),
                 scope_v1="OBSERVED", observations_v1=dict(before=point, after=deepcopy(point)))
    path = owner._write_unified_manifest(
        qualification_id=RUN, started_at="2025-01-01T00:00:00Z", principal_id="fixture",
        fingerprint="fixture", preflight=preflight, runs={}, toolchain={"suites": {"standard": suite}},
        cleanup={"status": "PASS"})
    doc = json.loads(Path(path).read_text())
    item = doc["toolchain_suites"]["standard"]

    def project():
        return evidence.checkpoints(ROOT, doc, item, "standard", {"state": "OBSERVED"}, {"linked": True})

    pair = project()
    assert pair["prepared_pair"] and "private-fixture" not in str(pair)
    assert pair["before"]["storage_known"] is None and pair["physical_device"] is None
    assert pair["execution_authorization"] is False
    for field in ("qualification_id", "members_sha256_v1", "scope_v1"):
        old = item[field]
        item[field] = digest("other")
        with pytest.raises(ValueError):
            project()
        item[field] = old
    doc["runtime"]["revision_sha"] = "f" * 40
    with pytest.raises(ValueError):
        project()
