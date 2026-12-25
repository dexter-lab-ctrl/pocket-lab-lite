"""QL-I machine grant guard regressions, authored for independent qualification."""
import pytest

from api_fastapi.services import qualification_host_policy as host
from api_fastapi.services import lite_lifecycle_release_machine as machine


def test_machine_policy_does_not_accept_env_only(monkeypatch):
    monkeypatch.setenv("POCKETLAB_COORDINATED_LIVE_QUALIFICATION", "1")
    monkeypatch.setattr(host.q, "assert_safe", lambda: None)
    monkeypatch.setattr(host, "_protected_read", lambda: b"{}")
    with pytest.raises(PermissionError):
        host.approved()


def test_artifact_and_trust_pins_are_exact():
    policy = {"source_head": "a" * 40, "runtime": {
        "policy_revision": "r1", "baseline_sha": "9" * 40, "metadata_sha256": "b" * 64,
        "source_sha256": "c" * 64, "frontend_sha256": "d" * 64,
        "root_sha256": "e" * 64, "attestation_root_sha256": "f" * 64}}
    scope = {"source_commit": policy["source_head"], "baseline_commit": "9" * 40, "policy_baseline": "r1",
             **{k: policy["runtime"][k] for k in ("metadata_sha256", "source_sha256", "frontend_sha256")}}
    trust = {k: policy["runtime"][k] for k in ("root_sha256", "attestation_root_sha256")}
    host.match_scope(policy, scope, trust)
    scope["frontend_sha256"] = "0" * 64
    with pytest.raises(PermissionError):
        host.match_scope(policy, scope, trust)


def test_human_cannot_enter_machine_admission():
    with pytest.raises(PermissionError):
        machine.binding_for(None, {"actor": {"type": "human"},
            "authorization": {"role": "Owner", "owner_authority": True}}, None, {})


def test_machine_grant_ttl_bounded_by_session():
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    short = (now + timedelta(minutes=2)).isoformat()
    assert machine.expires_at(now, short) == short
    assert machine.expires_at(now, (now + timedelta(hours=1)).isoformat()) == (now + timedelta(minutes=10)).isoformat()


def test_promotion_pins_not_taken_from_caller(monkeypatch):
    monkeypatch.setattr(host, "approved", lambda: ({"runtime":{
        "promotion_key_sha256":"a"*64, "recovery_key_sha256":"b"*64}}, "c"*64))
    binding = {"authority_type":"qualification_machine","machine":{"policy_digest":"c"*64}}
    host.promotion_pins(binding,"a"*64,"b"*64)
    with pytest.raises(PermissionError):
        host.promotion_pins(binding,"a"*64,"d"*64)
