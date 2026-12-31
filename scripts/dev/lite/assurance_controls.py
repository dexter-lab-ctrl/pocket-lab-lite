"""A narrow edition-specific association, independent of scanner and approval policy."""
from __future__ import annotations

import json
import re

import yaml

from assurance_catalog import REGISTRIES, sources
from assurance_source import digest, read
from assurance_trace import require

EDITION = "5.0.0"
STANDARD = "https://github.com/OWASP/ASVS/releases/tag/v5.0.0_release"
TEST = "tests/backend/test_lite_security_assurance_scenario_contracts.py"
THREATS = "security/threat-model-scenarios.json"
# ID, existing control, surface, required observations, scope, additional manual evidence
MAPPING = (
    ("3.3.2", "CTRL-HUMAN-SESSION-CSRF", "browser", ("cookie-security-posture",),
     "Browser session cookie isolation", "Review SameSite choices against each cookie purpose"),
    ("3.5.1", "CTRL-HUMAN-SESSION-CSRF", "API",
     ("cross-origin-session-abuse", "csrf-protected-mutation"),
     "Origin checks on protected mutations", "Review authenticated mutations and preflight assumptions"),
    ("8.2.2", "CTRL-API-CONTROL", "recovery",
     ("authorization-resource-boundary", "recovery-object-authorization"),
     "Foreign recovery object rejection for the selected synthetic identity", None),
)
APPLICABILITY = ("APPLICABLE", "NOT_APPLICABLE", "UNKNOWN", "HUMAN_REVIEW_REQUIRED")


def validate(mapping, scenarios, tools, threats):
    controls = {item["id"] for item in threats["controls"]}
    controls.update(c for path in threats["attack_paths"] for c in path["controls"])
    seen = set()
    for code, control, surface, refs, scope, manual in mapping:
        require(code in {"3.3.2", "3.5.1", "8.2.2"} and code not in seen and control in controls
                and surface and scope.strip() and refs and len(set(refs)) == len(refs)
                and (manual is None or manual.strip()))
        seen.add(code)
        for ref in refs:
            require(ref in scenarios and control in scenarios[ref]["controls"])
            evidence = scenarios[ref]["evidence_tools"]
            require(evidence and set(evidence) <= tools.keys())


def definitions(root):
    sources(root)
    from storage.source import Metadata
    raw = [read(root, path) for path in REGISTRIES]
    tools, scenarios, suites = [yaml.load(data, Loader=Metadata) for data in raw]
    require([v["schema_version"] for v in (tools, scenarios, suites)] == ["2.0.0", "1.1.0", "1.0.0"])
    def index(rows):
        items = {r["id"]: r for r in rows}
        require(len(rows) == len(items) and all(re.fullmatch(r"[a-z0-9._-]{1,96}", k) for k in items))
        return items
    t, s = index(tools["toolchain"]), index(scenarios["scenarios"])
    threats = json.loads(read(root, THREATS))
    validate(MAPPING, s, t, threats)
    require(read(root, TEST) and suites["target_scope"] == "local_server_host_only")
    for profile in suites["profiles"].values():
        require(set(profile.get("external_scenarios", [])) <= s.keys())
    return dict(tools=t, scenarios=s, suites=suites["profiles"],
                hashes=dict(zip(("tools", "scenarios", "suites"), map(digest, raw))),
                mapping=digest([EDITION, MAPPING, threats["schema_version"]]))


def assess(registry, rows, *, current):
    results = []
    for code, control, surface, refs, scope, manual in MAPPING:
        statuses = [rows.get(k, "NOT_ASSESSED") for k in refs]
        if "FAIL" in statuses:
            status = "FAIL"
        elif not current and any(k in rows for k in refs):
            status = "STALE"
        elif all(state == "NOT_ASSESSED" for state in statuses):
            status = "NOT_ASSESSED"
        elif all(state == "PASS" for state in statuses) and not manual:
            status = "PASS"
        else:
            status = "PARTIAL"
        results.append(dict(id=f"v{EDITION}-{code}", control=control, surface=surface,
                            scope=scope, applicability="APPLICABLE", requires=manual,
                            observations=dict(zip(refs, statuses)), status=status))
    return dict(edition=EDITION, mapping=registry["mapping"], source=STANDARD, test=TEST,
                applicable=len(results), assessed=sum(r["status"] in ("PASS", "FAIL") for r in results),
                controls=results, certification=False)
