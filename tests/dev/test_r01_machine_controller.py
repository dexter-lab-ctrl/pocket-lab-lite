"""Source-only QL-I machine controller boundaries; no live services."""
import pytest

from scripts.dev.lite import qualification_machine_controller as q


@pytest.mark.parametrize("origin", [
    "https://127.0.0.1:12345", "http://localhost:12345",
    "http://127.0.0.1:12345/path", "http://127.0.0.1:12345?x=1",
    "http://user@127.0.0.1:12345", "http://192.0.2.1:12345",
])
def test_direct_api_rejects_nonexact_origin(origin):
    with pytest.raises(q.Blocked, match="QLI_DIRECT_API_REQUIRED"):
        q.direct_request(origin)


def test_direct_api_rejects_other_endpoints():
    request = q.direct_request("http://127.0.0.1:12345")
    with pytest.raises(q.Blocked, match="QLI_RUNTIME_API_SCOPE_DENIED"):
        request("POST", "/api/lite/devices")


def test_no_redirect():
    assert q.NoRedirect().redirect_request(None, None, 302, "", {}, "http://192.0.2.1/") is None


def test_machine_prepare_does_not_replay_started_run(monkeypatch):
    monkeypatch.setattr(q, "checked", lambda run: (run, {}, "a" * 64))
    with pytest.raises(q.Blocked, match="QLI_RUNTIME_MACHINE_ALREADY_STARTED"):
        q.prepare({"machine_authority": {"state": "starting"}})


def test_machine_activate_never_replays_started_cutover(monkeypatch):
    monkeypatch.setattr(q, "checked", lambda run: (run, {}, "a" * 64))
    with pytest.raises(q.Blocked, match="QLI_RUNTIME_CHECKPOINT_NOT_CURRENT"):
        q.activate({"phase": "machine_cutover_started"}, authorization=None,
                   promotion_public_key=None, recovery_authorization=None, recovery_public_key=None)
