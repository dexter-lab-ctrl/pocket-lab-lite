"""Pure QL-I live producer scope resolution; never grants execution authority.

The independent runner must supply pins from its protected policy, not compute
them from the candidate. This module does not establish custody or egress
enforcement and intentionally has no execution or standalone CLI entry point.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re

MAX_CONTRACT_BYTES = 1024 * 1024
CASES = {
    "Q4-005": ("cache-github", "syft", "github-release"),
    "Q4-006": ("cache-pypi", "semgrep", "pypi-venv"),
}


class ScopeError(ValueError):
    pass


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ScopeError("QLI_DUPLICATE_CONTRACT_KEY")
        result[key] = value
    return result


def _pinned_document(raw: bytes, expected: str) -> dict:
    if (not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_CONTRACT_BYTES
            or not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected)):
        raise ScopeError("QLI_TRUSTED_CONTRACT_PIN_REQUIRED")
    if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected):
        raise ScopeError("QLI_TRUSTED_CONTRACT_CHANGED")
    try:
        result = json.loads(raw, object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ScopeError("QLI_CONTRACT_INVALID") from exc
    if not isinstance(result, dict):
        raise ScopeError("QLI_CONTRACT_INVALID")
    return result


def _one(rows, field, value):
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ScopeError("QLI_CONTRACT_INVALID")
    found = [row for row in rows if row.get(field) == value]
    if len(found) != 1:
        raise ScopeError("QLI_SCOPE_NOT_UNIQUE")
    return found[0]


def resolve_live_scope(case_id: str, architecture: str, *,
                       catalog_bytes: bytes, tools_bytes: bytes,
                       trusted_catalog_sha256: str, trusted_tools_sha256: str) -> dict:
    """Resolve a fixed existing producer route and preserve Enhanced classification.

    A matching result is a planning input, not a grant. The protected executor
    must still enforce independently approved source, network, and resource scope.
    """
    if case_id not in CASES or architecture not in ("amd64", "arm64"):
        raise ScopeError("QLI_LIVE_SCOPE_UNSUPPORTED")
    catalog = _pinned_document(catalog_bytes, trusted_catalog_sha256)
    tools = _pinned_document(tools_bytes, trusted_tools_sha256)
    lane, tool_id, method = CASES[case_id]
    case = _one(catalog.get("cases"), "case_id", case_id)
    tool = _one(tools.get("tools"), "id", tool_id)
    profiles = catalog.get("assurance_profiles")
    if not isinstance(profiles, list) or any(not isinstance(row, dict) for row in profiles):
        raise ScopeError("QLI_ASSURANCE_CLASSIFICATION_REQUIRED")
    classified = [row for row in profiles if case_id in row.get("case_ids", [])]
    if (len(classified) != 1 or classified[0].get("profile") != "enhanced"
            or classified[0].get("classification") != "ENHANCED_REQUIRED"):
        raise ScopeError("QLI_ASSURANCE_CLASSIFICATION_REQUIRED")
    if (case.get("command") != ["python", "scripts/dev/lite/dev_storage_real_case.py", lane]
            or case.get("producer") != "developer-tool-cache"
            or case.get("artifact_class") != "managed-cache-generation-payload"
            or case.get("profile") != "p4-managed-cache-payload/v1"):
        raise ScopeError("QLI_CASE_ROUTE_CHANGED")
    install = tool.get("install")
    version = tool.get("version")
    if (not isinstance(install, dict) or install.get("method") != method
            or not isinstance(version, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", version)
            or version in (".", "..")):
        raise ScopeError("QLI_TOOL_IDENTITY_CHANGED")
    if method == "github-release":
        patterns = install.get("asset_regex")
        if (install.get("repository") != "anchore/syft"
                or tool.get("source") != "https://github.com/anchore/syft"
                or not isinstance(patterns, dict) or not patterns.get(architecture)):
            raise ScopeError("QLI_TOOL_SCOPE_CHANGED")
    elif (install.get("package") != "semgrep" or install.get("version") != version
          or tool.get("source") != "https://pypi.org/project/semgrep/"
          or architecture not in install.get("supported_arches", [])):
        raise ScopeError("QLI_TOOL_SCOPE_CHANGED")
    budget = case.get("resource_budget")
    if (not isinstance(budget, dict) or any(
            type(budget.get(key)) is not int or budget[key] <= 0
            for key in ("seconds", "output_bytes"))):
        raise ScopeError("QLI_CASE_BUDGET_INVALID")
    return {
        "case_id": case_id, "lane": lane, "tool_id": tool_id,
        "tool_version": version, "architecture": architecture,
        "source": tool["source"], "method": method,
        "installation_contract": install,
        "resource_budget": budget, "assurance_profile": "enhanced",
        "classification": "ENHANCED_REQUIRED", "fresh_generation_required": True,
        "catalog_sha256": trusted_catalog_sha256, "tools_sha256": trusted_tools_sha256,
        "execution_authorization": False,
    }
