"""Consume only existing local reports. Comparison is advisory, not a gate."""
from __future__ import annotations

from datetime import datetime, timezone
from math import isfinite
import re
from statistics import median

from assurance_inputs import RUN, checkout, member, outcome, parse_json, read_owned
from assurance_results import adapt
from assurance_security import uint, utc, VERSION
from assurance_source import DIGEST, SHA, digest
from assurance_trace import require

BUDGET = "src/performance/litePerformanceBudget.js"
ANDROID = "src/performance/liteAndroidBaselinePolicy.js"
CHECK = "scripts/dev/lite/check-ui-performance-evidence.mjs"
CLASSES = ("WITHIN_BASELINE", "APP_INCREMENTAL_COST", "PLATFORM_DOMINATED", "MIXED", "INCONCLUSIVE")
# Unit, provider, direction. Context is never optimized as a performance score.
METRICS = {
    "p50_frame_ms": ("ms", "frame sampler", "lower"),
    "p95_frame_ms": ("ms", "frame sampler", "lower"),
    "max_frame_ms": ("ms", "frame sampler", "lower"),
    "target_smooth_frame_ratio": ("ratio", "frame sampler", "higher"),
    "target_severe_frame_ratio": ("ratio", "frame sampler", "lower"),
    "gate_smooth_frame_ratio": ("ratio", "frame sampler", "higher"),
    "gate_severe_frame_ratio": ("ratio", "frame sampler", "lower"),
    "max_long_task_ms": ("ms", "browser observer", "lower"),
    "max_long_animation_frame_ms": ("ms", "browser observer", "lower"),
    "max_event_duration_ms": ("ms", "browser observer", "lower"),
    "react_commit_p95_ms": ("ms", "React profiler", "lower"),
    "duration_ms": ("ms", "Playwright attempt", "lower"),
    "rss_kib": ("KiB", "isolated sampled RSS", "context"),
    "root_bytes": ("bytes", "isolated tree", "context"),
    "runtime_root_bytes": ("bytes", "isolated runtime", "context"),
    "destination_bytes": ("bytes", "isolated destination", "context"),
    "run_root_bytes": ("bytes", "Android disposable tree", "context"),
    "run_root_files": ("files", "Android disposable tree", "context"),
    "free_bytes": ("bytes", "Android filesystem", "context"),
    "memory_available_bytes": ("bytes", "Android MemAvailable", "context"),
    "load_1m": ("load", "Android load average", "context"),
    "battery_level_percent": ("percent", "Android state", "context"),
    "thermal_status": ("code", "Android thermal service", "context"),
    "plugged": ("code", "Android battery service", "context"),
    "evidence_bytes": ("bytes", "selected receipt length", "context"),
}
FRAMES = tuple(METRICS)[:10]
MATCH = ("owner", "lane", "role", "case", "method", "policy", "platform", "arch", "runtime",
         "browser", "viewport", "theme", "fixture", "topology", "cache", "load", "clock",
         "window", "device", "conditions", "checkout_kind", "sample_method")
FORMATS = ("ui", "android", "physical", "playwright", "controller", "isolated")
UI = re.compile(r"(?:mocked|live)-(?:desktop|mobile)-[a-z0-9._-]{1,96}-[a-z0-9._-]{1,36}")
BASELINE = re.compile(r"[a-z0-9][a-z0-9._-]{0,99}")


def metric(key, value, count, *, role=None):
    unit, provider, direction = METRICS[key]
    if value is None:
        return dict(id=key, unit=unit, value=None, samples=0, provider=provider, role=role)
    require(type(value) in (int, float) and isfinite(value) and 0 <= value <= 2**53-1
            and uint(count, 1_000_000) > 0)
    if unit in ("bytes", "KiB", "files", "code"):
        uint(value)
    if unit in ("ratio", "percent", "ms", "code"):
        require(value <= {"ratio": 1, "percent": 100, "ms": 86_400_000, "code": 255}[unit])
    return dict(id=key, unit=unit, value=value, samples=count, provider=provider, role=role)


def series(kind, key, raw, commit, tree, lane, role):
    require(not commit or SHA.fullmatch(commit) and commit != "0"*40)
    context = dict.fromkeys(MATCH)
    context.update(owner=kind, lane=lane, role=role)
    return dict(schema_version="assurance-performance/v1", execution_authorization=False,
                context=context, declared=commit, commit=commit, tree=tree, artifact=None,
                run=digest(key), receipt=digest(raw), observed=None, status="UNKNOWN", cleanup=None,
                gate=None, target=None, react_gate=None, gate_source=None, classification=None,
                paired=None, attempts=[], metrics=[metric("evidence_bytes", len(raw), 1)],
                missing=[], pins=None, variability=None, summary=None)


def frames(payload, count):
    rows = [metric(k, payload.get(k), count) for k in FRAMES]
    if all(payload.get(k) is not None for k in FRAMES[:3]):
        require(payload["p50_frame_ms"] <= payload["p95_frame_ms"] <= payload["max_frame_ms"])
    return rows


def reference(root, kind, key):
    require(".." not in key and (UI if kind == "ui" else BASELINE).fullmatch(key))
    prefix = "ui-performance-" if kind == "ui" else "ui-performance-android-baseline-"
    return member(root, ".pocketlab-dev/performance", prefix + key + ".json", private=False)


def browser(root, kind, key, raw):
    doc = parse_json(raw)
    commit = doc["source_commit"]
    require(SHA.fullmatch(commit) and doc["schema_version"] == "1.0.0" and doc["sanitized"] is True
            and type(doc["gate_passed"]) is bool and type(doc["target_met"]) is bool
            and isinstance(doc["gate_violations"], list) and doc["gate_passed"] == (not doc["gate_violations"]))
    mode, project = doc["mode"], doc["browser_project"]
    if kind == "android":
        require(mode == "live" and project == "android-cdp-baseline" and
                doc["qualification_surface"] == "android-cdp-baseline-normalized" and
                doc["rendering_surface"] == "physical-android-chrome" and
                doc["evidence_type"] == "android-baseline-normalized-interaction" and
                doc["baseline_schema_version"] == "1.0.0")
        label = doc["performance_evidence_id"] or doc["interaction_scope"] + "." + doc["interaction"]
        require(re.sub("[^a-z0-9._-]+", "-", label.lower()).strip("-")[:100] == key)
        lane = "android-browser"
    else:
        require(mode in ("mocked", "live") and project in (mode+"-desktop", mode+"-mobile")
                and UI.fullmatch(key) and key.startswith(project + "-" + doc["interaction"] + "-"))
        lane = "mock-browser" if mode == "mocked" else "live-browser"
    row = series(kind, key, raw, *checkout(root, commit), lane, "renderer")
    row.update(gate=doc["gate_passed"], target=doc["target_met"], gate_source=BUDGET,
               status="OBSERVED" if doc["gate_passed"] else "FAIL")
    ctx = row["context"]
    ctx.update(case=digest([project, doc["interaction"], doc.get("performance_evidence_id")]),
               clock="browser-raf", sample_method="frame-percentile/v1")
    if kind == "android":
        return android(row, doc)
    count = uint(doc["frame_count"], 1_000_000)
    if count < 20:
        row["missing"].append("INSUFFICIENT_FRAMES")
    if count:
        row["metrics"].extend(frames(doc, count))
    if doc["react_profile_available"] is True:
        require(type(doc["react_commit_gate_passed"]) is bool)
        row["react_gate"] = doc["react_commit_gate_passed"]
        if not row["react_gate"]:
            row["status"] = "FAIL"
        if uint(doc["react_commit_count"], 1_000_000):
            row["metrics"].append(metric("react_commit_p95_ms", doc["react_commit_p95_ms"],
                                         doc["react_commit_count"]))
    elif mode == "mocked":
        row["missing"].append("PROFILER_UNAVAILABLE")
    binding = doc.get("measurement_v1")
    if not binding or not binding.get("checkout"):
        row["missing"].append("CHECKOUT_UNKNOWN")
        return row
    actual = binding["checkout"]
    require(SHA.fullmatch(actual["commit"]) and SHA.fullmatch(actual["tree"]))
    sha, tree = checkout(root, actual["commit"])
    require(tree is None or tree == actual["tree"])
    row.update(commit=sha, tree=tree)
    if sha != commit:
        row["missing"].append("DECLARED_CHECKOUT_DIFFERS")
    require(type(binding["hosted"]) is bool and utc(binding["observed"]) <= datetime.now(timezone.utc))
    row["observed"] = binding["observed"]
    require(1 <= uint(binding["attempt"], 32) and uint(binding["repetition"], 1024) >= 0)
    row["attempts"].append([binding["attempt"]])
    if binding["attempt"] != 1:
        row["missing"].append("RETRY")
    if binding["hosted"]:
        ctx["lane"] = "hosted-mock" if mode == "mocked" else "hosted-live"
    method = binding["method"]
    require(method is None or DIGEST.fullmatch(method))
    ctx.update(method=method, policy=method, window=str(uint(binding["settle_ms"], 86_400_000)),
               checkout_kind="hosted-merge-or-other" if sha != commit else "reported-head",
               topology="mock" if mode == "mocked" else None)
    for name, allowed in (("arch", ("arm64", "x64", "arm")), ("platform", ("linux", "win32", "darwin")),
                          ("theme", ("light", "dark", "daylight", "system"))):
        if binding[name] in allowed:
            ctx[name] = binding[name]
    if binding["engine"] in ("chromium", "webkit", "firefox") and VERSION.fullmatch(binding["browser"] or ""):
        ctx["browser"] = binding["engine"] + "-" + binding["browser"]
    if VERSION.fullmatch(binding["runtime"] or ""):
        ctx["runtime"] = binding["runtime"]
    viewport = binding["viewport"]
    if viewport:
        ctx["viewport"] = digest([uint(viewport[k], 32768) for k in ("width", "height")])
    row["run"] = digest([binding["collection"], binding["repetition"]])
    return row


def android(row, doc):
    n = uint(doc["repetition_count"], 5)
    m = uint(doc["platform_baseline_sample_count"], 30)
    states, native = doc["device_state_samples"], doc["baseline_classification"]
    require(native in CLASSES and type(doc["baseline_comparable"]) is bool and
            isinstance(states, list) and len(states) <= 5 and
            uint(doc["interaction_summary"]["sample_count"]) == n and
            uint(doc["platform_baseline"]["sample_count"]) == m and
            isinstance(doc["baseline_delta"], dict) and isinstance(doc["baseline_reasons"], list))
    row["classification"] = native
    row["gate_source"] = CHECK
    ctx = row["context"]
    ctx.update(platform="Android", topology="physical-cdp", sample_method="median-of-runs/v1",
               method="android-adjacent-controls/v1", checkout_kind="candidate-control")
    if n:
        require(all(doc.get(k) == doc["interaction_summary"].get(k) for k in FRAMES))
        row["metrics"].extend(frames(doc["interaction_summary"], n))
    baseline = frames(doc["platform_baseline"], m) if m else []
    reasons = row["missing"]
    if n < 3 or m < 6 or m != n*6 or len(states) != n:
        reasons.append("INSUFFICIENT_OR_UNPAIRED")
    if not doc["baseline_comparable"] or native == "INCONCLUSIVE":
        reasons.append("NATIVE_INCONCLUSIVE")
    if any(v["value"] is None for v in baseline + row["metrics"]):
        reasons.append("METRIC_MISSING")
    versions = doc["android_chrome_versions"]
    if len(versions) == 1 and VERSION.fullmatch(versions[0]):
        ctx["browser"] = versions[0]
    else:
        reasons.append("BROWSER_CHANGED_OR_UNKNOWN")
    paired = doc.get("paired_v1")
    if not paired:
        reasons.append("PAIR_PROVENANCE_MISSING")
    else:
        require(paired["method"] == ctx["method"] and DIGEST.fullmatch(paired["policy"]))
        ctx["policy"] = paired["policy"]
        observations = paired["observations"]
        require(len(observations) == n and len({x["receipt"] for x in observations}) == n)
        values, previous = [], None
        for i, obs in enumerate(observations):
            require(obs["run"] == f"run-{i+1:02d}" and DIGEST.fullmatch(obs["receipt"]))
            if obs["verified"] is not True or obs["controlVerified"] is not True:
                reasons.append("CONTROL_OR_ARTIFACT_UNVERIFIED")
            if obs["start"] and obs["end"]:
                start, end = utc(obs["start"]), utc(obs["end"])
                require(start < end <= datetime.now(timezone.utc) and (not previous or previous <= start))
                state_at = states[i].get("captured_at") if i < len(states) else None
                if not state_at or not start <= utc(state_at) <= end:
                    reasons.append("DEVICE_STATE_WINDOW_UNKNOWN")
                previous, row["observed"] = end, obs["end"]
            else:
                reasons.append("CLOCK_UNKNOWN")
            if obs["p95_frame_ms"] is not None:
                values.append(metric("p95_frame_ms", obs["p95_frame_ms"], 1)["value"])
            exits = obs["exits"]
            if not exits:
                reasons.append("ATTEMPTS_UNKNOWN")
            else:
                require(isinstance(exits, list) and len(exits) <= 3)
                row["attempts"].append([uint(v, 255) for v in exits])
                if len(exits) > 1:
                    reasons.append("RETRY")
                if any(exits):
                    reasons.append("QUALIFIER_FAILURE")
            require(DIGEST.fullmatch(obs["workload"]))
        if values:
            row["variability"] = dict(metric="p95_frame_ms", minimum=min(values), maximum=max(values),
                                      median=median(values), samples=len(values))
        if len(values) != n or not values or abs(median(values) - doc["p95_frame_ms"]) > 0.0051:
            reasons.append("SAMPLE_MISMATCH")
        for field in ("viewport", "workload"):
            pins = {o[field] for o in observations}
            if len(pins) != 1 or None in pins:
                reasons.append(field.upper() + "_CHANGED_OR_UNKNOWN")
            else:
                require(DIGEST.fullmatch(next(iter(pins))))
                if field == "viewport":
                    ctx[field] = next(iter(pins))
        row["pins"] = digest(observations)
    for i, state in enumerate(states):
        require(state["run"] == f"run-{i+1:02d}" and state["sanitized"] is True and state["schema_version"] == "1.0.0")
        for field in ("battery_level_percent", "thermal_status", "plugged"):
            row["metrics"].append(metric(field, state.get(field), 1, role=state["run"]))
    if any(s.get("foreground_package") != "com.android.chrome" for s in states):
        reasons.append("FOREGROUND_UNCONFIRMED")
    if any(s.get("screen_on") is not True or s.get("battery_saver") is not False for s in states):
        reasons.append("SCREEN_OR_SAVER_UNCERTAIN")
    if any(s.get("thermal_status") is None or s.get("plugged") is None
           or s.get("battery_level_percent") is None for s in states):
        reasons.append("DEVICE_CONDITIONS_UNKNOWN")
    elif len({(s["thermal_status"], s["plugged"]) for s in states}) > 1:
        reasons.append("DEVICE_CONDITIONS_CHANGED")
    if n and m and not any(v["value"] is None for v in baseline + row["metrics"]):
        fields = {"p95_frame_ms": "p95_frame_ms", "smooth_frame_ratio": "target_smooth_frame_ratio",
                  "severe_frame_ratio": "target_severe_frame_ratio", "long_task_ms": "max_long_task_ms",
                  "long_animation_frame_ms": "max_long_animation_frame_ms", "event_duration_ms": "max_event_duration_ms"}
        for name, field in fields.items():
            delta = doc["baseline_delta"][name]
            tolerance = 0.000051 if name.endswith("ratio") else 0.0051
            require(type(delta) in (int, float) and abs(
                doc[field] - doc["platform_baseline"][field] - delta) <= tolerance)
    if not row["tree"]:
        reasons.append("TREE_UNAVAILABLE")
    row["paired"] = dict(baseline=baseline, attribution=native if not reasons else "INCONCLUSIVE",
                         relative_policy=ANDROID, hard_gate_waived=False)
    return row


def physical(root, key, raw):
    doc = parse_json(raw)
    commit = doc["candidate_sha"]
    require(RUN.fullmatch(key) and doc["schema_version"] == 2 and doc["run_id"] == key
            and doc["repository"] == "dexter-lab-ctrl/pocket-lab-lite"
            and doc["qualification_mode"] == "PHYSICAL ANDROID CANDIDATE" and doc["sanitized"] is True
            and SHA.fullmatch(commit) and doc["auth_profile"]["credential_values_excluded"] is True
            and doc["auth_profile"]["test_auth_bypass"] is False
            and all(doc["candidate_components"][k] == commit for k in ("fastapi", "worker", "node_agent", "supervisor")))
    snap = doc["source_snapshot"]
    require(DIGEST.fullmatch(snap["manifest_sha256"]) and snap["symlinks"] is False
            and snap["production_configuration_files"] is False and utc(doc["started_at"]) <=
            utc(doc["finished_at"]) <= datetime.now(timezone.utc))
    row = series("physical", key, raw, *checkout(root, commit), "android-pair", "controller")
    row.update(artifact=snap["manifest_sha256"], observed=doc["finished_at"], status=outcome(doc["status"]),
               cleanup=outcome(doc["cleanup"]["status"]))
    row["context"].update(platform="Android", topology="isolated-reverse-loopback")
    for role in ("server_phone", "secondary_phone"):
        if doc[role].get("status") != "PASS":
            row["missing"].append(role.upper() + "_UNOBSERVED")
            continue
        observed = doc["resources"].get("observed", {}).get(role, {})
        for k in ("free_bytes", "memory_available_bytes", "run_root_bytes", "run_root_files", "load_1m"):
            row["metrics"].append(metric(k, observed.get(k), 1, role=role))
    row["missing"].append("BATTERY_THERMAL_UNOBSERVED")
    return row


def load(root, kind, key, case=None):
    require(kind in FORMATS and key)
    if kind in ("android", "ui"):
        return browser(root, kind, key, reference(root, kind, key))
    if kind == "physical":
        return physical(root, key, read_owned(root, "isolated", key))
    raw = read_owned(root, kind, key)
    report = adapt(root, kind, key, raw)
    meta = report["meta"]
    lane = {"isolated": "isolated", "controller": "controller", "playwright": "browser-tests"}[kind]
    row = series(kind, key, raw, meta["commit"], meta["tree"], lane,
                 "renderer" if kind == "playwright" else "server" if kind == "isolated" else "controller")
    row.update(status=meta["original"] or "OBSERVED", summary=report["health"],
               artifact=meta.get("artifacts"), pins=digest(meta["pins"]), missing=list(meta["missing"]))
    row["context"].update(topology=meta["target"], case=case, method=meta["schema"])
    for field, val in meta["resources"].items():
        if field in METRICS:
            row["metrics"].append(metric(field, val, 1))
    for r in report["rows"]:
        if r["stage"] == "cleanup":
            row["cleanup"] = r["status"]
        if case and r["case"] == case:
            row["metrics"].append(metric("duration_ms", r["duration_ms"], 1, role="attempt-"+str(r["attempt"])))
    if case and not any(r["case"] == case for r in report["rows"]):
        row["missing"].append("CASE_UNAVAILABLE")
    return row


def compare(current, prior=None, allow_change=False):
    reasons = list(current["missing"])
    result = dict(disposition="INCOMPARABLE", reasons=[], changes=[], hard_gate_waived=False, causal=False)
    if prior is None:
        if current["paired"]:
            if not reasons:
                result["disposition"] = current["paired"]["attribution"]
                samples = {v["id"]: v for v in current["metrics"]}
                for control in current["paired"]["baseline"]:
                    candidate = samples[control["id"]]
                    require(candidate["unit"] == control["unit"])
                    result["changes"].append(dict(metric=control["id"], unit=control["unit"],
                                                  delta=candidate["value"] - control["value"]))
        else:
            reasons.append("BASELINE_REQUIRED")
    else:
        reasons.extend(prior["missing"])
        if current["run"] == prior["run"] or current["receipt"] == prior["receipt"]:
            reasons.append("SAME_RUN")
        if not allow_change and current["commit"] != prior["commit"]:
            reasons.append("SOURCE_CHANGE_REQUIRES_OPT_IN")
        if current["commit"] == prior["commit"] and (
                current["tree"] != prior["tree"] or current["artifact"] != prior["artifact"]):
            reasons.append("CONFLICTING_SOURCE")
        if not current["observed"] or not prior["observed"] or utc(current["observed"]) <= utc(prior["observed"]):
            reasons.append("CLOCK_UNKNOWN_OR_UNORDERED")
        for v in (current, prior):
            require(v["schema_version"] == "assurance-performance/v1" and v["execution_authorization"] is False
                    and DIGEST.fullmatch(v["receipt"]) and DIGEST.fullmatch(v["run"]))
            if v["artifact"]:
                require(DIGEST.fullmatch(v["artifact"]))
            if v["tree"]:
                require(SHA.fullmatch(v["tree"]) and v["tree"] != "0"*40)
            if v["commit"]:
                require(SHA.fullmatch(v["commit"]) and v["commit"] != "0"*40)
            if not v["tree"] or not v["commit"] or not v["artifact"]:
                reasons.append("SOURCE_OR_ARTIFACT_UNKNOWN")
            if v["status"] not in ("PASS", "OBSERVED") or v["cleanup"] not in (None, "PASS"):
                reasons.append("RUN_INCOMPLETE")
        for k in MATCH:
            a, b = current["context"][k], prior["context"][k]
            if not a or not b or a != b:
                reasons.append(k.upper() + "_UNMATCHED")
        def by_key(v):
            rows = [r for r in v["metrics"] if METRICS[r["id"]][2] != "context"]
            result = {(r["id"], r["role"]): r for r in rows}
            require(len(rows) == len(result))
            return result
        a, b = by_key(current), by_key(prior)
        if not a or a.keys() != b.keys():
            reasons.append("METRIC_SET_CHANGED")
        directions = set()
        for k in sorted(a.keys() & b.keys()):
            left, right = a[k], b[k]
            field = k[0]
            for r in (left, right):
                require(r == metric(field, r["value"], r["samples"], role=r["role"]))
            if left["samples"] != right["samples"] or None in (left["value"], right["value"]):
                reasons.append("SAMPLES_UNMATCHED")
            if not reasons:
                diff = left["value"] - right["value"]
                result["changes"].append(dict(metric=field, delta=diff, unit=left["unit"]))
                if diff:
                    directions.add("IMPROVEMENT" if (diff > 0) == (METRICS[field][2] == "higher") else "REGRESSION")
        if not reasons:
            result["disposition"] = "MIXED" if len(directions) > 1 else next(iter(directions), "UNCHANGED")
    if reasons:
        result.update(changes=[], reasons=sorted(set(reasons)))
    return result
