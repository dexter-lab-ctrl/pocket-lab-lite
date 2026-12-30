"""In-memory synthetic cases. No Playwright, physical target or producer invocation."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance as cli
import assurance_edge as edge
import assurance_performance as perf
from assurance_source import canonical, digest
from assurance_plan import schema

COMMIT = "b" * 40
TREE = "c" * 40
RUN = "1" * 24


def android():
    metrics = {name: 0 for name in perf.FRAMES}
    metrics.update(p50_frame_ms=16, p95_frame_ms=40, max_frame_ms=47,
                   target_smooth_frame_ratio=0.7, gate_smooth_frame_ratio=0.9)
    states, pairs = [], []
    for i in range(1, 4):
        name = f"run-{i:02d}"
        states.append(dict(run=name, sanitized=True, schema_version="1.0.0",
                           battery_level_percent=65, thermal_status=0, screen_on=True,
                           battery_saver=False, plugged=1, foreground_package="com.android.chrome",
                           captured_at=f"2025-01-0{i}T10:00:05Z", device="private-canary"))
        pairs.append(dict(run=name, start=f"2025-01-0{i}T10:00:00Z", end=f"2025-01-0{i}T10:01:00Z",
                          receipt=digest(name), exits=[0], verified=True, controlVerified=True,
                          p95_frame_ms=40, workload=digest("home"), viewport=digest("fixture")))
    return dict(**metrics, source_commit=COMMIT, sanitized=True, mode="live", browser_project="android-cdp-baseline",
                schema_version="1.0.0", baseline_schema_version="1.0.0", gate_passed=False, target_met=False,
                gate_violations=["p95_frame_ms"], baseline_classification="PLATFORM_DOMINATED",
                baseline_reasons=[], baseline_comparable=True, android_chrome_versions=["153.0.0.0"],
                rendering_surface="physical-android-chrome", device_state_samples=states, interaction="scroll",
                performance_evidence_id="home.scroll", evidence_type="android-baseline-normalized-interaction",
                qualification_surface="android-cdp-baseline-normalized", repetition_count=3,
                platform_baseline_sample_count=18, platform_baseline=dict(**metrics, sample_count=18),
                interaction_summary=dict(**metrics, sample_count=3),
                paired_v1=dict(method="android-adjacent-controls/v1", policy=digest("policy"), observations=pairs),
                baseline_delta=dict(p95_frame_ms=0, long_task_ms=0, long_animation_frame_ms=0,
                                    smooth_frame_ratio=0, severe_frame_ratio=0, event_duration_ms=0))


@pytest.fixture(autouse=True)
def local(monkeypatch):
    monkeypatch.setattr(perf, "checkout", lambda root, sha: (sha, TREE))


def browser(doc):
    return perf.browser(ROOT, "android", "home.scroll", canonical(doc))


def test_native_attribution_keeps_the_failed_gate():
    row = browser(android())
    schema(ROOT, "performance", row)
    assert row["status"] == "FAIL" and row["gate"] is False
    result = perf.compare(row)
    assert result["disposition"] == "PLATFORM_DOMINATED" and not result["hard_gate_waived"]
    assert row["variability"]["median"] == 40 and b"private-canary" not in canonical(row)


@pytest.mark.parametrize("breakage", ["chrome", "attempt", "failure", "state", "clock", "focus", "partial", "controls", "legacy"])
def test_inconclusive_never_converts_to_pass(breakage):
    doc = android()
    first = doc["paired_v1"]["observations"][0]
    if breakage == "chrome":
        doc["android_chrome_versions"].append("155.0")
    elif breakage == "attempt":
        first["exits"] = [1, 0]
    elif breakage == "failure":
        first["exits"] = [1]
    elif breakage == "state":
        doc["device_state_samples"][0]["thermal_status"] = 3
    elif breakage == "clock":
        doc["device_state_samples"][1].pop("captured_at")
    elif breakage == "focus":
        doc["device_state_samples"][1]["foreground_package"] = "private-canary"
    elif breakage == "partial":
        doc["baseline_comparable"] = False
    elif breakage == "controls":
        first["controlVerified"] = False
    else:
        del doc["paired_v1"]
    row = browser(doc)
    assert row["classification"] == "PLATFORM_DOMINATED" and row["gate"] is False
    assert perf.compare(row)["disposition"] == "INCOMPARABLE"


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), -1, 2**64, "42"])
def test_numeric_contracts(value):
    with pytest.raises((ValueError, TypeError)):
        perf.metric("duration_ms", value, 3)
    assert perf.metric("rss_kib", 0, 1)["value"] == 0
    assert perf.metric("rss_kib", None, 1)["samples"] == 0
    with pytest.raises(ValueError):
        perf.metric("gate_smooth_frame_ratio", 2, 1)
    with pytest.raises(ValueError):
        perf.metric("battery_level_percent", 90, 0)


def test_receipt_and_time_bounds():
    for bad in ("../x", "/tmp/file", "https://example.invalid", "x.json/other"):
        with pytest.raises(ValueError):
            perf.reference(ROOT, "android", bad)
    for field, bad in (("schema_version", "2"), ("source_commit", "HEAD"), ("repetition_count", 6),
                       ("rendering_surface", "mock"), ("sanitized", False), ("p95_frame_ms", 1)):
        doc = android()
        doc[field] = bad
        with pytest.raises(ValueError):
            browser(doc)
    doc = android()
    doc["paired_v1"]["observations"][0]["end"] = "2024-01-01T00:00:00Z"
    with pytest.raises(ValueError):
        browser(doc)


def matched():
    # Internal compatibility contract, deliberately independent of native availability.
    a = perf.series("ui", "a", b"a", COMMIT, TREE, "mock-browser", "renderer")
    for key in perf.MATCH:
        a["context"][key] = a["context"][key] or digest(key)
    a.update(status="OBSERVED", observed="2025-01-02T00:00:00Z", gate=True, artifact=digest("a"))
    a["metrics"].append(perf.metric("p95_frame_ms", 17, 4))
    b = deepcopy(a)
    b.update(commit="a"*40, declared="a"*40, run=digest("b"), tree="d"*40, receipt=digest("receipt"),
             observed="2025-01-01T00:00:00Z", artifact=digest("b"))
    b["metrics"][-1]["value"] = 15
    return a, b


@pytest.mark.parametrize("field", perf.MATCH)
def test_match_is_conjunctive(field):
    a, b = matched()
    for val in ("other", None):
        b["context"][field] = val
        r = perf.compare(a, b, True)
        assert r["disposition"] == "INCOMPARABLE" and not r["changes"]


def test_matched_series_and_unit_rejection():
    a, b = matched()
    assert perf.compare(a, b)["disposition"] == "INCOMPARABLE"
    assert perf.compare(a, b, True)["disposition"] == "REGRESSION"
    assert perf.compare(b, a, True)["disposition"] == "INCOMPARABLE"
    b["metrics"][-1]["value"] = 18
    assert perf.compare(a, b, True)["disposition"] == "IMPROVEMENT"
    a["metrics"].append(perf.metric("max_frame_ms", 22, 4))
    b["metrics"].append(perf.metric("max_frame_ms", 21, 4))
    assert perf.compare(a, b, True)["disposition"] == "MIXED"
    b["metrics"][-1]["samples"] = 2
    assert perf.compare(a, b, True)["disposition"] == "INCOMPARABLE"
    b["metrics"][-1]["unit"] = "seconds"
    with pytest.raises(ValueError):
        perf.compare(a, b, True)


def test_physical_role_linkage_and_sanitization():
    doc = dict(schema_version=2, qualification_mode="PHYSICAL ANDROID CANDIDATE", run_id=RUN,
               repository="dexter-lab-ctrl/pocket-lab-lite", candidate_sha=COMMIT, status="FAIL", sanitized=True,
               candidate_components=dict.fromkeys(("fastapi", "worker", "node_agent", "supervisor"), COMMIT),
               auth_profile=dict(credential_values_excluded=True, test_auth_bypass=False),
               source_snapshot=dict(manifest_sha256=digest("candidate"), symlinks=False,
                                    production_configuration_files=False),
               server_phone=dict(status="PASS", device="private-canary"), secondary_phone=dict(status="NOT RUN"),
               resources=dict(observed=dict(server_phone=dict(memory_available_bytes=1024))),
               started_at="2025-01-01T00:00:00Z", finished_at="2025-01-01T00:01:00Z",
               cleanup=dict(status="FAIL"))
    row = perf.physical(ROOT, RUN, canonical(doc))
    assert row["cleanup"] == "FAIL" and "SECONDARY_PHONE_UNOBSERVED" in row["missing"]
    assert b"private-canary" not in canonical(row)
    with pytest.raises(ValueError):
        perf.physical(ROOT, "2"*24, canonical(doc))
    doc["candidate_components"]["worker"] = "f"*40
    with pytest.raises(ValueError):
        perf.physical(ROOT, RUN, canonical(doc))


def test_mock_vs_declared_checkout():
    doc = android()
    doc.update(browser_project="mocked-mobile", mode="mocked", frame_count=30, react_profile_available=False,
               measurement_v1=dict(checkout=dict(commit="e"*40, tree=TREE), hosted=True, method=digest("x"),
                 attempt=2, repetition=0, observed="2025-01-01T00:01:00Z", platform="linux", arch="arm64",
                 runtime="24.0.0", browser=None, engine=None, viewport=None, collection="private-canary",
                 settle_ms=200, theme="light"))
    row = perf.browser(ROOT, "ui", "mocked-mobile-scroll-test", canonical(doc))
    assert row["context"]["lane"] == "hosted-mock" and row["declared"] != row["commit"]
    assert {"DECLARED_CHECKOUT_DIFFERS", "RETRY", "PROFILER_UNAVAILABLE"} <= set(row["missing"])
    assert b"private-canary" not in canonical(row)


def test_host_and_resources(monkeypatch):
    monkeypatch.setattr(edge.platform, "system", lambda: "Linux")
    monkeypatch.setattr(edge.platform, "release", lambda: "generic-custom-microsoft-kernel")
    assert edge.host() == "wsl2"
    cap = dict(status="VERIFIED", physical="UNKNOWN", accounting="INCOMPLETE", reasons=[],
               boundaries=[dict(boundary="guest", free_bytes=2000)], reservation="uncertain",
               peak_bytes=None, peak_inodes=None)
    assert set(edge.concerns(cap, "wsl2")) == {"BACKING_VOLUME_UNPROVEN", "ACCOUNTING_INCOMPLETE",
                                               "CLAIM_ACTIVE_OR_UNKNOWN", "FULL_PEAK_UNPROVEN"}
    cap.update(physical="VERIFIED", peak_bytes=100, peak_inodes=50)
    cap["boundaries"].append(dict(boundary="physical", free_bytes=500))
    assert edge.concerns(cap, "wsl2") == ["ACCOUNTING_INCOMPLETE", "CLAIM_ACTIVE_OR_UNKNOWN"]


def test_inert_console(monkeypatch, capsys):
    monkeypatch.setattr(edge, "load", lambda *args: browser(android()))
    for route in ("performance:summary", "performance:compare", "performance:reproduce", "edge:matrix"):
        assert cli.main([route, "--report", "android", "--run", "home.scroll", "--format", "json"]) == 0
        doc = json.loads(capsys.readouterr().out)
        assert doc["execution_authorization"] is doc["reproduction"]["dispatch"] is False
        assert doc["reproduction"]["owner"] == "lite:ui:perf:android:baseline"
        assert all(not x["authorized"] and not x["qualified"] for x in doc["matrix"])
    for fmt in ("text", "rich"):
        assert cli.main(["edge:matrix", "--format", fmt]) == 0
        assert "Collector" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.options(["edge:preflight", "--lane", "../bad"])


def test_pair_cannot_supply_narrow_native_or_installed_proof():
    import assurance_remote_evidence as evidence

    snap = digest("staged")
    row = dict(commit=COMMIT, artifact=snap, run=digest(RUN))
    doc = dict(candidate_sha=COMMIT, run_id=RUN, source_snapshot=dict(manifest_sha256=snap),
               auth_profile=dict(profile="qualification-owner + fleet-role-qualifier",
                                 owner_equivalent=True, test_auth_bypass=False),
               server_phone=dict(status="PASS", api_process_owned=True, worker_process_owned=True,
                                 api_loopback_only=True, production_pm2_used=False,
                                 production_api_replaced=False, device="private-canary"),
               secondary_phone=dict(status="NOT RUN"), scenarios={})
    pair = evidence.physical_scope(ROOT, doc, row)
    assert pair["server_phone"] == "PROCESS_OBSERVED" and pair["secondary_phone"] == "UNOBSERVED"
    assert pair["role"] == "SEPARATE_OWNER_EQUIVALENT" and not pair["execution_authorization"]
    assert pair["installed_artifact"] is pair["device_identity"] is pair["ordinary_origin"] is None
    assert "private-canary" not in str(pair)
    for change in (dict(endpoint_classes=dict(api="other")), dict(auth_profile=dict(profile="unknown")),
                   dict(source_snapshot=dict(manifest_sha256=digest("foreign"))),
                   dict(scenarios=dict(server_phone_candidate_runtime=dict(status="NOT RUN"))),
                   dict(scenarios=dict(candidate_staging=dict(status="PASS", manifest_sha256=digest("wrong"))))):
        with pytest.raises(ValueError):
            evidence.physical_scope(ROOT, dict(doc, **change), row)
