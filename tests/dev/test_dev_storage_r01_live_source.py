"""QL-I source status and pure producer planning regressions; no live effects."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_r01_live_scope as scope
import dev_storage_r01_live_status as status


def _inputs():
    catalog = (ROOT / "contracts/dev-storage/p4-qualification-cases.json").read_bytes()
    tools = (ROOT / "contracts/metadata/documentation-security-tools.json").read_bytes()
    return dict(catalog_bytes=catalog, tools_bytes=tools,
                trusted_catalog_sha256=hashlib.sha256(catalog).hexdigest(),
                trusted_tools_sha256=hashlib.sha256(tools).hexdigest())


@pytest.mark.parametrize("case,tool", [("Q4-005", "syft"), ("Q4-006", "semgrep")])
@pytest.mark.parametrize("arch", ["amd64", "arm64"])
def test_resolve_existing_live_routes(case, tool, arch):
    result = scope.resolve_live_scope(case, arch, **_inputs())
    assert result["tool_id"] == tool
    assert result["fresh_generation_required"] is True
    assert result["classification"] == "ENHANCED_REQUIRED"
    assert result["execution_authorization"] is False


def test_candidate_contract_mutation_rejected():
    inputs = _inputs()
    inputs["tools_bytes"] += b" "
    with pytest.raises(scope.ScopeError, match="QLI_TRUSTED_CONTRACT_CHANGED"):
        scope.resolve_live_scope("Q4-005", "amd64", **inputs)


def test_missing_pin_rejected():
    inputs = _inputs()
    inputs["trusted_catalog_sha256"] = ""
    with pytest.raises(scope.ScopeError, match="QLI_TRUSTED_CONTRACT_PIN_REQUIRED"):
        scope.resolve_live_scope("Q4-006", "amd64", **inputs)


@pytest.mark.parametrize("case,arch", [("Q4-008", "amd64"), ("Q4-005", "riscv64")])
def test_unknown_scope_rejected(case, arch):
    with pytest.raises(scope.ScopeError, match="QLI_LIVE_SCOPE_UNSUPPORTED"):
        scope.resolve_live_scope(case, arch, **_inputs())


def test_even_pinned_standard_reclassification_rejected():
    inputs = _inputs()
    catalog = json.loads(inputs["catalog_bytes"])
    for row in catalog["assurance_profiles"]:
        if "Q4-005" in row["case_ids"]:
            row["classification"] = "STANDARD"
    raw = json.dumps(catalog).encode()
    inputs.update(catalog_bytes=raw, trusted_catalog_sha256=hashlib.sha256(raw).hexdigest())
    with pytest.raises(scope.ScopeError, match="QLI_ASSURANCE_CLASSIFICATION_REQUIRED"):
        scope.resolve_live_scope("Q4-005", "amd64", **inputs)


def test_historical_status_not_current_authority():
    report = status.status(ROOT)
    assert report["status"] == "blocked"
    assert report["execution_authorization"] is False
    assert report["historical_qualification"]["overall_status"] == "PARTIAL"
    assert report["historical_qualification"]["current_qualification_evidence"] is False
    assert report["host_changes_applied"] is False


def test_unavailable_repository_fails_closed(tmp_path):
    report = status.status(tmp_path)
    assert report["source_identity"] is None
    assert report["historical_qualification"] is None
    assert report["status"] == "blocked"
    assert "QLI_SOURCE_IDENTITY_UNAVAILABLE" in report["reason_codes"]
    assert "QLI_HISTORICAL_EVIDENCE_UNAVAILABLE" in report["reason_codes"]
    assert list(tmp_path.iterdir()) == []


def test_piped_and_no_color_output(monkeypatch, capsys):
    report = status.status(ROOT)
    stream = io.StringIO()
    rendered = status.render(report, stream, {"NO_COLOR": "", "TERM": "xterm"}, width=30)
    assert "\x1b" not in rendered
    assert "QUALIFICATION BLOCKED" in rendered
    monkeypatch.setattr(status, "status", lambda: report)
    assert status.main(["--json"]) == 2
    raw = capsys.readouterr().out
    assert "\x1b" not in raw
    assert json.loads(raw)["production_access"] is False


def test_tty_no_color_and_ascii_fallback():
    class Terminal:
        encoding = "ascii"
        def isatty(self):
            return True
    report = {"source_identity": None, "historical_qualification": None,
              "checks": [{"label": "Independent anchor", "status": "Blocked"}],
              "next_action": "Complete source."}
    for env in ({"NO_COLOR": "", "TERM": "xterm"}, {"TERM": "dumb"}):
        output = status.render(report, Terminal(), env, width=20)
        assert "\x1b" not in output
        assert "─" not in output
        assert "Blocked" in output


def test_status_contract_rejects_authority_claim():
    from jsonschema import Draft202012Validator
    schema = json.loads((ROOT / "contracts/dev-storage/r01-ql-i-source-status.schema.json").read_bytes())
    validator = Draft202012Validator(schema)
    report = status.status(ROOT)
    validator.validate(report)
    report["execution_authorization"] = True
    assert not validator.is_valid(report)
    report["execution_authorization"] = False
    report["status"] = "ready"
    assert not validator.is_valid(report)
