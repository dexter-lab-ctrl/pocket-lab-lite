"""Synthetic publisher boundary only. No real key, workflow, runtime or network."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import release_preflight as gate

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def synthetic(stage):
    subject = gate.Subject("a"*40, "b"*40, "lite-2026.01.01.1", "stable", "c"*64,
                           "d"*64, "e"*64, 8192, "f"*64, None, "1"*64, 1,
                           None if stage == "prepare" else "2"*64,
                           "3"*64 if stage == "publish" else None)
    evidence = {}
    for key, owner in gate.obligations(stage).items():
        scope = ("OWNER" if key == "owner:approval" else
                 "ARTIFACT_BOUND" if key in gate.ARTIFACT_GATES else "EXACT_CANDIDATE")
        evidence[key] = gate.Observation(key, owner, stage, gate.binding(subject, key),
                                         scope, "VERIFIED", True, False, NOW,
                                         NOW + timedelta(minutes=1), gate.digest(key))
    return subject, evidence


@pytest.mark.parametrize("stage", gate.PURPOSES)
def test_synthetic_stage_requires_all_applicable_claims(stage):
    subject, proofs = synthetic(stage)
    assert {"lane:backend", "lane:full", "security:coverage", "platform:native",
            "ci:quick-and-docs", *gate.TRUST} <= set(proofs)
    assert ("owner:approval" in proofs) == (stage != "prepare")
    assert (set(proofs) & gate.ARTIFACT_GATES) == (
        set() if stage == "prepare" else gate.ARTIFACT_GATES)
    gate.reconcile(stage, subject, proofs.values(), NOW)
    for missing in proofs:
        with pytest.raises(gate.Denied):
            gate.reconcile(stage, subject, [p for key, p in proofs.items() if key != missing], NOW)
    with pytest.raises(gate.Denied):
        gate.reconcile(stage, subject, [*proofs.values(), next(iter(proofs.values()))], NOW)
    with pytest.raises(gate.Denied):
        gate.reconcile(stage, subject, proofs.values(), None)


@pytest.mark.parametrize("change", [
    dict(owner="developer"), dict(scope="FIXTURE"), dict(scope="PR_INTEGRATION"),
    dict(status="FAILED"), dict(status="PARTIAL"), dict(status="SKIPPED"),
    dict(complete=False), dict(revoked=True), dict(purpose="sign"),
    dict(observed=NOW + timedelta(seconds=1)), dict(expires=NOW), dict(expires=None),
    dict(binding="9"*64), dict(reference="unverified"),
])
def test_review_cannot_authorize_publishing(change):
    subject, proofs = synthetic("publish")
    proofs["owner:approval"] = replace(proofs["owner:approval"], **change)
    with pytest.raises(gate.Denied):
        gate.reconcile("publish", subject, proofs.values(), NOW)


@pytest.mark.parametrize("change", [
    dict(commit="8"*40), dict(tree="8"*40), dict(tag="lite-2026.01.01.2"),
    dict(channel="preview"), dict(build="8"*64), dict(dist="8"*64),
    dict(size=64), dict(manifest="8"*64), dict(coordinated="8"*64),
    dict(public_root="8"*64), dict(root_version=2), dict(definition="8"*64),
    dict(metadata="8"*64), dict(signed_assets="8"*64),
])
def test_bound_to_current_protected_attempt_and_bytes(change):
    subject, proofs = synthetic("publish")
    with pytest.raises(gate.Denied):
        gate.reconcile("publish", replace(subject, **change), proofs.values(), NOW)


def test_no_manual_pass_or_activation(monkeypatch):
    subject, proofs = synthetic("publish")
    monkeypatch.setenv("POCKETLAB_LANE_RECEIPTS", "1")
    with pytest.raises(gate.Denied, match="authority_unavailable"):
        gate.protected_observations("publish", subject)
    with pytest.raises(gate.Denied):
        gate.reconcile("publish", subject, [vars(p) for p in proofs.values()], NOW)
    with pytest.raises(gate.Denied):
        gate.reconcile("activate", subject, proofs.values(), NOW)


def test_boundary_reobserves_and_does_not_dispatch(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.syspath_prepend(str(ROOT / "pocket-lab-final-structure/runtime"))
    subject, proofs = synthetic("prepare")
    monkeypatch.setattr(gate.subprocess, "check_output", lambda *a, **kw: pytest.fail("dispatch"))
    monkeypatch.setattr(gate, "observe", lambda *a: subject)
    root = SimpleNamespace(expires="2026-01-02T00:00:00Z")
    args = ("prepare", ROOT, subject.tag, subject.commit, subject.channel, root)
    with pytest.raises(gate.Denied, match="authority_unavailable"):
        gate.preflight(*args)
    monkeypatch.setattr(gate, "protected_observations", lambda *a: (NOW, proofs.values()))
    gate.preflight(*args)
    reads = iter([subject, replace(subject, size=1)])
    monkeypatch.setattr(gate, "observe", lambda *a: next(reads))
    with pytest.raises(gate.Denied, match="inputs_changed"):
        gate.preflight(*args)


def test_workflow_orders_guards_before_irreversible_effects():
    text = (ROOT / gate.WORKFLOW).read_text().split("\n  publish-trusted:", 1)[1]
    assert "environment: pocketlab-release-signing" in text
    assert (text.index("gh attestation verify") < text.index("release_preflight.py prepare")
            < text.index("prepare_trusted_release_candidate.py")
            < text.index("release_preflight.py sign") < text.index("secrets.")
            < text.index("sign_trusted_release_candidate.py")
            < text.index("release_preflight.py publish") < text.index("git tag -a")
            < text.index("publish_trusted_release.py"))
    assert "assurance_readiness" not in text
    publisher = (ROOT / "scripts/dev/lite/publish_trusted_release.py").read_text()
    for operation in ("create", "upload", "edit"):
        before = publisher.split('gh("release","' + operation + '"', 1)
        assert len(before) == 2 and before[0].rstrip().endswith("fence()")
