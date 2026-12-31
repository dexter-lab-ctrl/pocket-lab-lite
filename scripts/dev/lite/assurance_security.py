"""Local cross-checks over the unified receipt and its fixed DEV-PC suite members."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import re
import time

from assurance_controls import assess, definitions
from assurance_inputs import MAX_ROWS, SECURITY, member, parse_json, read_owned
from assurance_results import adapt
from assurance_source import DIGEST, SHA, canonical, digest, git
from assurance_trace import require

SUITES = ("standard", "adversarial", "deep")
DEVPC = re.compile(r"devpc-[0-9]{8}T[0-9]{6}Z-[0-9]{1,10}")
SEVERITIES = ("info", "low", "medium", "high", "critical", "unknown")
SAST = ("bandit", "semgrep")
SCA = ("pip-audit", "npm-audit", "grype", "osv-scanner")
STATES = ("PASS", "FAIL", "FAILED", "PARTIAL", "NOT_RUN", "NOT_APPLICABLE", "BLOCKED", "NOT_ASSESSED")
ACTIONS = {"SCA": "Review the locked version and dependency chain. Retest the update.",
           "SAST": "Review the exact rule and location. Add a regression before retesting.",
           "SECRET": "Use the private incident process. Do not reproduce match data.",
           "RUNTIME": "Review the scoped policy and scenario evidence with the execution owner."}
MEMBERS = ("manifest", "toolchain", "scenarios", "findings", "runtime_tunnel")
VERSION = re.compile(r"v?[0-9]{1,6}(?:\.[0-9]{1,6}){1,4}(?:[-+][0-9a-z.-]{1,20})?", re.ASCII)
CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,16}")
PATH = re.compile(r"pocket-lab-final-structure/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_.-]+\.py")


def utc(value):
    require(isinstance(value, str) and len(value) <= 35 and "T" in value and value.endswith("Z"))
    return datetime.fromisoformat(value[:-1] + "+00:00")


def uint(value, maximum=2**53 - 1):
    require(type(value) is int and 0 <= value <= maximum)
    return value


def bundle(key, suite, *, transport=False):
    require(DEVPC.fullmatch(key) and suite in SUITES)
    directory = f".pocketlab-lite/evidence/runtime-security-assurance/{key}/{suite}"
    def read(name):
        return member(Path.home(), directory, name + ".json")
    receipt = read("checksums")
    checks = parse_json(receipt)
    require(checks["sanitized"] is True and set(checks) == {*MEMBERS, "sanitized"})
    data = {}
    for name in MEMBERS:
        raw = read(name.replace("_", "-"))
        require(checks[name] == "sha256:" + digest(raw))
        if name != "runtime_tunnel" or transport:
            data[name] = parse_json(raw)
            require(data[name]["sanitized"] is True)
    return data, digest(receipt)


def coordinate(row):
    tool = row["tool"]
    static = row.get("static_v1")
    if static is not None:
        require(tool in SAST and set(static) == {"rule", "path", "line"}
                and len(static["path"]) <= 220 and PATH.fullmatch(static["path"])
                and uint(static["line"], 1_000_000) > 0
                and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", static["rule"]))
        if not (re.fullmatch(r"B[0-9]{3}", static["rule"]) if tool == "bandit" else
                static["rule"].split(".")[-1] in ("pocketlab-no-shell-from-api", "pocketlab-no-direct-nats-from-frontend")):
            return "SAST", None, "NATIVE_ONLY"
        return "SAST", [tool, dict(static, rule=static["rule"].split(".")[-1])], "TOOL_RULE_LOCATION"
    package = row.get("package_v1")
    if package is not None:
        require(tool in SCA and set(package) == {"ecosystem", "package", "version", "manifest", "aliases"}
                and package["ecosystem"] in ("pypi", "npm") and package["manifest"] in (
                    "package-lock.json", "pocket-lab-final-structure/runtime/requirements.txt")
                and package["package"] == row["component"]
                and re.fullmatch(r"(?:@[a-zA-Z0-9_-]{1,48}/)?[a-zA-Z0-9][a-zA-Z0-9_.-]{0,78}", package["package"])
                and re.fullmatch(r"[a-zA-Z0-9.+_-]{1,80}", package["version"])
                and isinstance(package["aliases"], list) and len(package["aliases"]) <= 16
                and all(CVE.fullmatch(x) for x in package["aliases"]))
        advisory, _, name = row["advisory_key"].partition("|")
        aliases = set(package["aliases"])
        if CVE.fullmatch(advisory):
            aliases.add(advisory)
        if name == package["package"] and len(aliases) == 1 and (
                CVE.fullmatch(advisory) or re.fullmatch(r"GHSA-[a-z0-9-]{14}|PYSEC-[0-9-]+", advisory)):
            return "SCA", [package["ecosystem"], name, package["version"], package["manifest"],
                           next(iter(aliases))], "SAME_MANIFEST_VERSION_CVE"
    family = ("SECRET" if tool == "gitleaks" else "SCA" if tool in SCA else
              "SAST" if tool in SAST else "RUNTIME")
    return family, [tool, row["finding_id"], row.get("scenario_id")], "NATIVE_ONLY"


def group(reg, suite, records, bound):
    groups = {}
    for index, row in enumerate(records):
        tool, native = row["tool"], row["finding_id"]
        require(tool in reg["tools"] and row["suite"] == suite
                and re.fullmatch("assurance-tool:[a-f0-9]{32}", native)
                and row["runtime_target"] == "local_server_host_only")
        spec = reg["tools"][tool]
        scenario = row.get("scenario_id")
        require(scenario is None or scenario in reg["scenarios"])
        family, identity, reason = coordinate(row)
        # A provider key can conflate multiple versions or endpoints. Split uncertain rows.
        if reason == "NATIVE_ONLY" or not bound:
            identity, reason = [native, index], "INSUFFICIENT_COORDINATES"
        key = digest(["security-group/v1", suite, family, spec["execution_lane"], identity])
        item = groups.setdefault(key, dict(id=key, family=family, reason=reason, records=[],
                                          applicability="UNKNOWN", action=ACTIONS[family]))
        severity = row["severity"] if row["severity"] in SEVERITIES else "unknown"
        confidence = row.get("confidence")
        context = reg["scenarios"].get(scenario, {})
        def refs(field):
            known = {ref for v in reg["scenarios"].values() for ref in v.get(field, [])}
            return sorted(known.intersection(context.get(field, row.get(field, []))))[:16]
        item["records"].append(dict(tool=tool, id=native, ordinal=index, severity=severity,
            confidence=confidence if confidence in ("high", "medium", "low") else "unknown",
            scenario=scenario, stride=refs("stride"), owasp=refs("owasp"), controls=refs("controls"),
            attack_paths=refs("attack_paths"), provider_score=None, reachable=None,
            static=identity[1] if reason == "TOOL_RULE_LOCATION" else None, package=identity[:5] if reason == "SAME_MANIFEST_VERSION_CVE" else None))
    for item in groups.values():
        severities = {r["severity"] for r in item["records"]}
        item["conflicting"] = len(severities) > 1
        item["severity"] = max(severities, key=SEVERITIES.index)
        item["tools"] = sorted({r["tool"] for r in item["records"]})
    return groups


def execution(row, spec):
    name = row["tool_id"]
    require(row["sanitized"] is True and row["status"] in STATES
            and row["execution_lane"] == spec["execution_lane"]
            and row.get("target", spec["fixed_target"]) == spec["fixed_target"])
    duration = row.get("duration_ms")
    if duration is not None:
        uint(duration, 86_400_000)
    code = row.get("exit_code")
    require(code is None or type(code) is int and -255 <= code <= 255)
    version = row.get("version")
    present = isinstance(version, str) and VERSION.fullmatch(version)
    executed = row.get("execution_status") in ("PASS", "FAIL", "PARTIAL", "FAILED")
    timeout = row.get("failure_code") == "timed_out"
    limited = row.get("failure_code") == "output_limited"
    artifact = row.get("artifact", {})
    checksum = artifact.get("sha256")
    require(checksum is None or re.fullmatch("sha256:[0-9a-f]{64}", checksum))
    measured = {}
    for field in ("rss_bytes", "storage_delta_bytes", "battery", "temperature_c", "cpu"):
        value = row.get("resource", {}).get(field)
        measured[field] = value if type(value) in (int, float) and 0 <= value <= (
            100 if field == "battery" else 2**53 - 1) else None
    findings = row.get("findings", [])
    require(isinstance(findings, list) and uint(row.get("finding_count", len(findings)), MAX_ROWS) == len(findings))
    return dict(id=name, status=row["status"], installed=True if present else None, configured=True,
                version=version if present else None, executed=executed, qualified=None,
                target=spec["fixed_target"], lane=spec["execution_lane"], exit=code,
                duration_ms=duration, resource=measured, timeout=timeout, limited=limited,
                artifact=checksum, db_revision=None, cache_age=None, count=len(findings),
                comparable=bool(name in SAST and row.get("target") == spec["fixed_target"] and
                                row.get("parsed_v1") is True and row["status"] == "PASS" and present and
                                duration is not None and not row.get("failure_code") and
                                ((row.get("execution_status") == "PASS" and code == 0) or
                                 (row.get("execution_status") == "FAIL" and code == 1 and findings))))


def project(root, reg, key, suite, raw, data, evidence):
    require(SECURITY.fullmatch(key) and suite in SUITES)
    parent = parse_json(raw)
    native = adapt(root, "security", key, raw)
    item = parent["toolchain_suites"][suite]
    manifest = data["manifest"]
    members = item.get("members_sha256_v1")
    require(members is None or members == evidence)
    source = parent["source_sha"]
    require(DEVPC.fullmatch(item["qualification_id"]) and
            manifest["qualification_id"] == item["qualification_id"] and
            manifest["schema_version"] == "1.0.0" and manifest["suite"] == suite and
            manifest["status"] == item["status"] in ("PASS", "FAIL", "PARTIAL") and
            manifest["source_sha"] == source and manifest["raw_output_persisted"] is False and
            manifest["registry_sha256"] == item["registry_sha256"] == reg["hashes"]["tools"] and
            parent["identity"]["target_scope"] == "local_server_host_only" and
            parent["identity"]["purpose"] == "security.assurance" and
            parent["identity"]["profile"] == "security-assurance-runner" and
            parent["runtime"]["revision_sha"] == source and DIGEST.fullmatch(evidence))
    require(utc(parent["started_at"]) <= utc(manifest["started_at"]) <= utc(manifest["completed_at"])
            <= utc(parent["completed_at"]) <= datetime.now(timezone.utc))
    pins = parent["registry_hashes"]
    current = all(pins.get(k) in (v, "sha256:" + v) for k, v in reg["hashes"].items())
    pin = data["toolchain"].get("source_v1")
    if pin is not None:
        require(members and set(pin) == {"commit", "tree", "adapter", "rules"} and pin["commit"] == source and
                SHA.fullmatch(pin["tree"]) and pin["tree"] == native["meta"]["tree"]
                and all(DIGEST.fullmatch(pin[k]) for k in ("adapter", "rules")))
    tools, observations, findings = {}, {}, []
    expected = {k for k, v in reg["tools"].items() if suite in v["suite_membership"]}
    for row in data["toolchain"]["tools"]:
        tool = row["tool_id"]
        require(tool in expected and tool not in tools and row["suite"] == suite)
        tools[tool] = execution(row, reg["tools"][tool])
        for finding in row.get("findings", []):
            require(finding["tool"] == tool and len(findings) < MAX_ROWS)
            findings.append(finding)
    correlated = data["findings"]["findings"]
    ids = {r["finding_id"] for r in findings}
    require(uint(item["finding_count"], MAX_ROWS) == len(correlated) and
            all(r["finding_id"] in ids and r["suite"] == suite for r in correlated)
            and bool(correlated) == bool(findings))
    allowed = set(reg["suites"][suite].get("external_scenarios", ()))
    counts = Counter()
    for row in data["scenarios"]["scenarios"]:
        name, state = row["scenario_id"], row["status"]
        require(name in allowed and name not in observations and state in STATES)
        counts[state] += 1
        direct = row["observations"]
        required = {k for k in reg["scenarios"][name].get("evidence_tools", [])
                    if reg["tools"][k]["execution_lane"] != "server_phone_worker"}
        require(row["sanitized"] is True and set(row["required_tools"]) == required)
        complete = (direct and {o["tool"] for o in direct} == required
                    and row["human_review_required"] is False and
                    all(o["status"] == "PASS" and o["tool"] in required and tools[o["tool"]]["status"] == "PASS"
                        and tools[o["tool"]]["executed"] and not tools[o["tool"]]["timeout"]
                        and not tools[o["tool"]]["limited"] for o in direct)
                    and all(tools.get(k, {}).get("status") == "PASS" for k in row["required_tools"]))
        observations[name] = "PARTIAL" if state == "PASS" and not complete else state
    require(uint(item["scenario_count"], MAX_ROWS) == len(observations)
            and item["scenario_status_counts"] == dict(counts))
    groups = group(reg, suite, findings, pin is not None)
    if pin:
        coordinates = [r["static"]["path"] for g in groups.values() for r in g["records"] if r["static"]]
        if coordinates:
            require(len(set(coordinates)) <= 128)
            tracked = tracked_paths(root, pin["tree"], sorted(set(coordinates)))
            require(set(coordinates) <= tracked)
    missing = sorted(expected - tools.keys())
    gaps = sorted(allowed - observations.keys())
    full = bool(current and members and not missing and not gaps and native["meta"]["tree"]
                and manifest["status"] != "PARTIAL" and parent["cleanup"]["status"] == "PASS")
    scope = dict(owner="security_assurance_toolchain", run=digest(key), suite=suite,
                 target="local_server_host_only", commit=source, tree=native["meta"]["tree"],
                 receipt=digest([digest(raw), evidence]), registry=reg["hashes"],
                 producer=pin, completed=manifest["completed_at"], state=manifest["status"],
                 cleanup=parent["cleanup"]["status"] if parent["cleanup"]["status"] in STATES else "UNKNOWN",
                 linked=full, freshness="HISTORICAL" if current else "REGISTRY_DRIFT")
    return dict(scope=scope, tools=tools, groups=groups, scenarios=observations,
                missing_tools=missing, missing_scenarios=gaps, native_health=native["health"],
                assessment=assess(reg, observations, current=full),
                counts=dict(native=len(findings), correlated=len(correlated), groups=len(groups),
                            overlap=sum(len(g["tools"]) > 1 for g in groups.values())))


def load(root, reg, key, suite):
    start = time.monotonic()
    raw = read_owned(root, "security", key)
    data, proof = bundle(parse_json(raw)["toolchain_suites"][suite]["qualification_id"], suite)
    value = project(root, reg, key, suite, raw, data, proof)
    require(time.monotonic() - start <= 15)
    return value


def delta(now, old, allow_change):
    """Only a complete like-for-like static observation can support absence."""
    a, b = now["scope"], old["scope"]
    reasons = []
    if not a["linked"] or not b["linked"] or a["run"] == b["run"] or utc(a["completed"]) <= utc(b["completed"]):
        reasons.append("INCOMPLETE_OR_UNORDERED")
    if any(a[k] != b[k] for k in ("owner", "target", "suite", "registry")):
        reasons.append("SCOPE_CHANGED")
    if not allow_change and a["commit"] != b["commit"]:
        reasons.append("SOURCE_CHANGE_REQUIRES_OPT_IN")
    if not a["producer"] or not b["producer"]:
        reasons.append("UNBOUND_CHECKOUT")
    elif any(a["producer"][k] != b["producer"][k] for k in ("adapter", "rules")):
        reasons.append("RULES_CHANGED")
    result = {}
    for key in sorted(now["groups"].keys() | old["groups"].keys()):
        group = now["groups"].get(key) or old["groups"][key]
        tool = group["tools"][0]
        left, right = now["tools"].get(tool, {}), old["tools"].get(tool, {})
        why = list(reasons)
        if group["family"] == "SCA":
            why.append("DATABASE_OR_DEPENDENCY_PATH_UNKNOWN")
        elif group["reason"] != "TOOL_RULE_LOCATION":
            why.append("UNBOUND_TARGET")
        if key not in now["groups"] and group["family"] == "SAST":
            # A moved finding or an unlocatable row cannot prove a fix.
            old_static = group["records"][0]["static"]
            if any(r["tool"] == tool and (not r["static"] or not old_static or
                   r["static"]["rule"] == old_static["rule"]) for g in now["groups"].values()
                   for r in g["records"]):
                why.append("POSSIBLE_MOVED_FINDING")
        if left.get("version") != right.get("version"):
            why.append("TOOL_CHANGED")
        if not left.get("comparable") or not right.get("comparable"):
            why.append("INCOMPLETE_TOOL")
        state = ("INCOMPARABLE" if why else "NEW" if key not in old["groups"] else
                 "RESOLVED" if key not in now["groups"] else
                 "UNCHANGED" if now["groups"][key]["severity"] == old["groups"][key]["severity"]
                 else "EXISTING")
        result[key] = dict(state=state, reasons=why)
    return result


def tracked_paths(root, tree, paths):
    raw = git(root, "ls-tree", "-z", tree, "--", *paths)
    return {entry.split(b"\t", 1)[1].decode("ascii") for entry in raw.rstrip(b"\0").split(b"\0")
            if entry.startswith((b"100644 blob ", b"100755 blob "))}


def sarif(root, report):
    """Explicit stdout projection. Never read a source path, emit snippets, or upload."""
    require(report["scope"]["producer"] and report["scope"]["linked"])
    selected = [g for g in report["groups"].values() if g["reason"] == "TOOL_RULE_LOCATION"]
    require(len(selected) <= 128)
    paths = sorted({g["records"][0]["static"]["path"] for g in selected})
    tracked = tracked_paths(root, report["scope"]["tree"], paths) if paths else set()
    results = []
    for group in selected:
        row = group["records"][0]
        loc = row["static"]
        if loc["path"] not in tracked or not report["tools"][row["tool"]]["comparable"]:
            continue
        rule = row["tool"] + "." + loc["rule"].split(".")[-1]
        result = dict(ruleId=rule, message=dict(text="Review the normalized static finding in local custody."),
                      partialFingerprints={"pocketLabStatic/v1": group["id"]},
                      locations=[dict(physicalLocation=dict(artifactLocation=dict(uri=loc["path"]),
                                      region=dict(startLine=loc["line"])))],
                      properties=dict(nativeSeverity=group["severity"]))
        if group["severity"] != "unknown":
            result["level"] = {"high": "error", "critical": "error", "medium": "warning"}.get(group["severity"], "note")
        results.append(result)
    rules = sorted({r["ruleId"] for r in results})
    omitted = len(report["groups"]) - len(results)
    value = dict(version="2.1.0", runs=[dict(tool=dict(driver=dict(name="Pocket Lab Lite",
                 rules=[dict(id=rule) for rule in rules])), results=results,
                 properties=dict(omitted=omitted, reason="UNSUPPORTED_OR_UNBOUND_LOCATION",
                                 execution_authorization=False))])
    from assurance_plan import schema
    require(len(canonical(value)) <= 131072)
    schema(root, "sarif", value)
    return value

COMMANDS = ("security:overview", "security:findings", "security:coverage", "security:remediation", "security:sarif")


def follow_up(spec, obs):
    if spec["execution_lane"] == "server_phone_worker":
        return "CONSULT_WORKER_RECEIPT"
    if not obs:
        return "EVIDENCE_REQUIRED"
    if obs["timeout"] or obs["limited"]:
        return "INSPECT_RESOURCE_LIMIT"
    if obs["status"] != "PASS" or not obs["executed"]:
        return "REVIEW_PREREQUISITES_AND_EXIT"
    if obs["count"]:
        return "REVIEW_CONTRIBUTORS"
    if not obs["version"]:
        return "VERSION_UNVERIFIED"
    if obs["id"] in SCA and not obs["db_revision"]:
        return "CHECK_DATABASE_SCOPE"
    return "CONFIRM_SCENARIO_EVIDENCE"


def view(root, args, command):
    from assurance_review import binding, review
    from assurance_plan import incoming, schema
    import sys

    reg = definitions(root)
    suite = args.suite
    now = load(root, reg, args.run, suite) if args.run else None
    if command == "security:sarif":
        require(now is not None and args.format == "json")
        return sarif(root, now)
    require(now or not (args.baseline_run or args.review or args.case))
    prior = load(root, reg, args.baseline_run, suite) if args.baseline_run else None
    changes = delta(now, prior, args.compare_source) if prior else {}
    report = dict(schema_version="assurance-security/v1", command=command, suite=suite,
                  execution_authorization=False, inventory={key: len(reg[key]) for key in
                  ("tools", "suites", "scenarios")}, scope=now["scope"] if now else None,
                  baseline=prior["scope"] if prior else None, counts=now["counts"] if now else None,
                  assessment=now["assessment"] if now else assess(reg, {}, current=False),
                  page=args.page, selected=0, more=False, findings=[], changes=[], tools=[],
                  observations=[], review=None, missing=[], health=now["native_health"] if now else None,
                  guidance="Definitions only. Select an existing unified --run and --suite. No scanner started.")
    if now:
        report.update(missing=now["missing_tools"] + now["missing_scenarios"],
                      guidance="Review missing or failed evidence before requesting a new authorized suite."
                      if not now["scope"]["linked"] or now["scope"]["state"] != "PASS" else
                      "Historical suite only. Check tool versions, DB freshness and applicability separately.")
    if args.review:
        note = incoming(sys.stdin.buffer)
        if args.resolved_run:
            fixed = load(root, reg, args.resolved_run, suite)
            verified = review(root, note, prior, fixed, delta(fixed, prior, True))
            require(verified["state"] == "VERIFIED_RESOLVED")
            recurrence = delta(now, fixed, True).get(note["group"], {}).get("state")
            if recurrence == "NEW":
                verified.update(state="REGRESSED", reason="SAME_COORDINATE_RETURNED")
            else:
                verified.update(state="REOPENED", reason="REASSESS_NEW_SCOPE")
            report["review"] = verified
        else:
            report["review"] = review(root, note, prior or now, now, changes)
        require(not args.case or args.case == report["review"]["group"])
    if command == "security:overview":
        for name, tool in sorted(reg["tools"].items()):
            observation = now["tools"].get(name) if now else None
            report["tools"].append(dict(id=name, suites=tool["suite_membership"],
                lane=tool["execution_lane"], budget_seconds=tool["timeout_seconds"],
                capability=tool["required_capability"], resource_class=tool["resource_class"],
                follow_up=follow_up(tool, observation), observation=observation))
    if command == "security:coverage":
        profile = reg["suites"][suite]
        for key in sorted(set(profile["scenarios"]) | set(profile.get("external_scenarios", []))):
            spec = reg["scenarios"][key]
            report["observations"].append(dict(id=key, method=spec["safety_class"],
                status=now["scenarios"].get(key, "NOT_ASSESSED") if now else "NOT_ASSESSED",
                tools=spec.get("evidence_tools", []), controls=spec["controls"]))
    if now and command in ("security:findings", "security:remediation"):
        if args.tool:
            require(args.tool in reg["tools"])
        selected = []
        # Page by native contributor so one heavily repeated finding cannot starve later pages.
        for key in sorted(now["groups"].keys() | changes.keys()):
            owner = now if key in now["groups"] else prior
            group = owner["groups"][key]
            if args.case and args.case != key:
                continue
            for record in group["records"]:
                if (args.tool and args.tool != record["tool"]) or (
                        args.severity and args.severity != record["severity"]):
                    continue
                selected.append((key, owner, group, record))
        start = 32 * (args.page - 1)
        report.update(selected=len(selected), more=start + 32 < len(selected))
        for key, owner, group, record in selected[start:start+32]:
            report["findings"].append(dict(group=key, binding=binding(owner, key),
                family=group["family"], action=group["action"], reason=group["reason"],
                severity=group["severity"], conflict=group["conflicting"], native=record,
                current=owner is now, applicability="UNKNOWN", contributors=group["tools"]))
            report["changes"].append(changes.get(key, dict(state="UNKNOWN", reasons=["NO_BASELINE"])))
    schema(root, "security", report)
    return report


def render(view, report, tone):
    view.line(report["guidance"], "warn")
    view.line(f'{report["suite"]} | source inventory {report["inventory"]}')
    scope = report["scope"]
    if scope:
        view.field("Native suite", scope["state"], tone(scope["state"]))
        view.line(f'{scope["commit"]} / {scope["completed"]} / {scope["freshness"]}')
        view.line("Receipt | " + scope["receipt"])
        view.line("Findings | " + str(report["counts"]))
        view.line("Missing | " + (", ".join(report["missing"]) or "none recorded"))
    for item in report["tools"]:
        obs = item["observation"]
        view.field(item["id"], obs["status"] if obs else "UNOBSERVED")
        view.line(f'{item["lane"]} / {item["resource_class"]} / limit {item["budget_seconds"]} s')
        view.line(item["capability"] + " | " + item["follow_up"])
        if obs:
            view.line(f'Contributors {obs["count"]} | timeout {obs["timeout"]} | output limited {obs["limited"]}')
            view.line(f'Version {obs["version"] or "unknown"} | exit {obs["exit"]} | '
                      + (str(obs["duration_ms"]) + " ms" if obs["duration_ms"] is not None else "time unknown"))
    for item in report["observations"]:
        view.field(item["id"], item["status"], tone(item["status"]))
    assessment = report["assessment"]
    view.line(f'ASVS {assessment["edition"]} | assessed {assessment["assessed"]}/{assessment["applicable"]} local mappings')
    for item in assessment["controls"]:
        view.field(item["id"], item["status"], tone(item["status"]))
        view.line(item["scope"] + " | " + (item["requires"] or "Selected observations only"))
    for item, change in zip(report["findings"], report["changes"]):
        row = item["native"]
        view.field(row["tool"], row["severity"] + " / " + change["state"])
        view.line(f'{row["id"]} | confidence {row["confidence"]} | applicability unknown')
        view.line(item["group"] + " / " + item["reason"])
        view.line(item["action"] + " " + ", ".join(change["reasons"]))
        view.line("Contributors | " + ", ".join(item["contributors"]))
        if row["static"]:
            loc = row["static"]
            view.line(f'{loc["rule"]} | {loc["path"]} line {loc["line"]}')
        if row["package"]:
            view.line("Manifest scope | " + " / ".join(row["package"]))
    if report["more"]:
        view.line("More records available with --page " + str(report["page"] + 1))
    if report["review"]:
        view.line("Advisory only | " + report["review"]["state"] + " / " + report["review"]["reason"], "warn")
