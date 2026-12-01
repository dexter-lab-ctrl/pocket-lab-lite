from __future__ import annotations

import importlib.util
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "scripts/dev/lite/ui_performance_candidate_server.py"


def _module():
    spec = importlib.util.spec_from_file_location("pocketlab_ui_performance_candidate_server", MODULE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_candidate_manifest_is_exact_sha_and_sanitized():
    candidate = _module()
    sha = "a" * 40
    manifest = candidate.candidate_manifest(sha)
    assert manifest["source_commit"] == sha
    assert manifest["qualification_surface"] == "devpc_candidate_loopback"
    assert manifest["runtime_transport"] == "ssh_loopback_to_server_phone_caddy"
    assert manifest["browser_secret_persisted"] is False
    assert manifest["sanitized"] is True
    assert not any("token" in key or "signature" in key for key in manifest)


def test_candidate_manifest_rejects_non_commit_identity():
    candidate = _module()
    with pytest.raises(candidate.CandidateServerError, match="candidate_source_commit_invalid"):
        candidate.candidate_manifest("not-a-sha")


def test_candidate_manifest_can_identify_a_devpc_isolated_runtime(monkeypatch):
    candidate = _module()
    monkeypatch.setenv("POCKETLAB_CANDIDATE_RUNTIME_TRANSPORT", "devpc_loopback_isolated_candidate")
    manifest = candidate.candidate_manifest("a" * 40)
    assert manifest["runtime_transport"] == "devpc_loopback_isolated_candidate"


def test_trusted_lifecycle_fixture_is_explicit_and_sanitized(monkeypatch):
    candidate = _module()
    assert candidate.trusted_lifecycle_ui_fixture_enabled() is False
    monkeypatch.setenv(candidate.TRUSTED_LIFECYCLE_FIXTURE_ENV, "1")
    manifest = candidate.candidate_manifest("a" * 40)
    payload = candidate.trusted_lifecycle_ui_fixture_payload()
    review = candidate.trusted_lifecycle_ui_fixture_review()
    assert manifest["trusted_lifecycle_ui_fixture"] is True
    assert payload["qualification_fixture"] is True
    assert payload["execution_eligible"] is False
    assert payload["sanitized"] is True
    assert review["confirmation_required"] is True
    assert review["execution_eligible"] is False
    assert "purpose" not in review
    assert not any("token" in key or "secret" in key or "password" in key for key in payload)


@pytest.mark.parametrize(
    "path,allowed",
    [
        ("/api/lite/status", True),
        ("/api/lite/catalog?screen=home", True),
        ("/api/lite/harness/status", False),
        ("/api/lite/harness/browser/bridge", False),
        ("/api/status", False),
        ("/ws/events", False),
    ],
)
def test_candidate_proxy_is_lite_api_only(path, allowed):
    candidate = _module()
    assert candidate.is_allowed_api_path(path) is allowed


@pytest.mark.parametrize(
    "path,allowed",
    [
        ("/api/lite/system-health/incidents/health-0123456789abcdef01234567/diagnose", True),
        ("/api/lite/system-health/incidents/health-0123456789abcdef01234567/repair", True),
        ("/api/lite/system-health/incidents/health-0123456789abcdef01234567/preflight", True),
        ("/api/lite/lifecycle/preferences/review", True),
        ("/api/lite/lifecycle/boundary/review", True),
        ("/api/lite/lifecycle/preferences", False),
        ("/api/lite/lifecycle/boundary", False),
        ("/api/lite/lifecycle/boundary/revoke", False),
        ("/api/lite/harness/browser/bridge", False),
    ],
)
def test_candidate_mode_allows_only_qualified_review_writes(path, allowed):
    candidate = _module()
    assert candidate.is_allowed_candidate_write(path) is allowed


def test_candidate_proxy_forwards_safe_read_nonce(monkeypatch):
    candidate = _module()
    nonce = "plr-test-read-12345678"
    forwarded = {}

    class FakeResponse:
        status = 200
        reason = "OK"

        def __init__(self):
            self.chunks = [b"{}", b""]

        def getheaders(self):
            return [("Content-Type", "application/json"), ("X-Pocket-Lab-Read-Nonce", nonce)]

        def read(self, _size=-1):
            return self.chunks.pop(0)

    class FakeConnection:
        def __init__(self, *_args, **_kwargs):
            self.response = FakeResponse()

        def request(self, method, path, *, body=None, headers=None):
            forwarded.update(headers or {})
            assert method == "GET"
            assert path == "/api/lite/system-health/summary"
            assert body is None

        def getresponse(self):
            return self.response

        def close(self):
            return None

    class FakeHandler(candidate.CandidateRequestHandler):
        pass

    handler = object.__new__(FakeHandler)
    handler.command = "GET"
    handler.path = "/api/lite/system-health/summary"
    handler.server = SimpleNamespace(source_commit="a" * 40)
    handler.headers = {"X-PocketLab-Read-Nonce": nonce}
    handler.wfile = BytesIO()
    handler.send_response = lambda *_args: None
    handler.send_header = lambda *_args: None
    handler.end_headers = lambda: None
    monkeypatch.setattr(candidate.http.client, "HTTPConnection", FakeConnection)

    handler._proxy_api()

    assert forwarded["X-PocketLab-Read-Nonce"] == nonce


def test_candidate_repair_signals_parent_without_logging_request_data(monkeypatch, tmp_path):
    candidate = _module()
    signal_path = tmp_path / "browser-recovery-repair-seen"
    monkeypatch.setenv("POCKETLAB_CANDIDATE_BROWSER_RECOVERY_SIGNAL_FILE", str(signal_path))

    class FakeResponse:
        status = 202
        reason = "Accepted"

        def getheaders(self):
            return [("Content-Type", "application/json")]

        def read(self, _size=-1):
            return b'{"status":"admitted"}'

    class FakeConnection:
        def __init__(self, *_args, **_kwargs):
            self.response = FakeResponse()

        def request(self, method, path, *, body=None, headers=None):
            assert method == "POST"
            assert path.endswith("/repair")
            assert body == b"{}"

        def getresponse(self):
            return self.response

        def close(self):
            return None

    class FakeHandler(candidate.CandidateRequestHandler):
        pass

    handler = object.__new__(FakeHandler)
    handler.command = "POST"
    handler.path = "/api/lite/system-health/incidents/health-0123456789abcdef01234567/repair"
    handler.server = SimpleNamespace(source_commit="a" * 40)
    handler.headers = {"X-Pocket-Lab-Qualification-Bridge": "bridge"}
    handler.wfile = BytesIO()
    handler.send_response = lambda *_args: None
    handler.send_header = lambda *_args: None
    handler.end_headers = lambda: None
    monkeypatch.setattr(candidate.http.client, "HTTPConnection", FakeConnection)

    handler._proxy_api(body=b"{}")

    assert signal_path.read_text(encoding="utf-8") == "repair_seen\n"


def test_candidate_api_target_is_loopback_tls_and_fail_closed(monkeypatch, tmp_path):
    candidate = _module()
    assert candidate.candidate_api_target() == ("http", candidate.CADDY_HTTP_LOCAL_PORT, None)
    ca = tmp_path / "candidate-ca.pem"
    ca.write_text("not a certificate", encoding="utf-8")
    monkeypatch.setenv("POCKETLAB_CANDIDATE_API_LOCAL_PORT", "12345")
    monkeypatch.setenv("POCKETLAB_CANDIDATE_API_SCHEME", "https")
    monkeypatch.setenv("POCKETLAB_CANDIDATE_API_CA_FILE", str(ca))
    with pytest.raises(candidate.CandidateServerError, match="candidate_api_ca_invalid"):
        candidate.candidate_api_target()
    monkeypatch.setenv("POCKETLAB_CANDIDATE_API_SCHEME", "http")
    with pytest.raises(candidate.CandidateServerError, match="candidate_api_tls_required"):
        candidate.candidate_api_target()


def test_candidate_static_path_stays_inside_dist(tmp_path):
    candidate = _module()
    (tmp_path / "index.html").write_text("candidate", encoding="utf-8")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("asset", encoding="utf-8")
    assert candidate.safe_dist_file(tmp_path, "/") == (tmp_path / "index.html").resolve()
    assert candidate.safe_dist_file(tmp_path, "/assets/app.js") == (assets / "app.js").resolve()
    assert candidate.safe_dist_file(tmp_path, "/../outside.js") is None
    assert candidate.safe_dist_file(tmp_path, "/assets/../index.html") == (tmp_path / "index.html").resolve()



def test_candidate_baseline_control_is_static_and_sha_bound():
    candidate = _module()
    sha = "b" * 40
    body = candidate.baseline_control_html(sha).decode("utf-8")
    assert 'data-pocketlab-baseline-control="true"' in body
    assert f'name="pocketlab-candidate-sha" content="{sha}"' in body
    assert "<script" not in body
    assert "/api/" not in body
    assert "token" not in body.casefold()


def test_candidate_build_disables_only_candidate_service_worker_registration():
    config = (ROOT / "vite.config.js").read_text(encoding="utf-8")
    main = (ROOT / "src/main.jsx").read_text(encoding="utf-8")
    script = (ROOT / "scripts/dev/lite/run-ui-performance-android-candidate.sh").read_text(encoding="utf-8")

    assert "VITE_POCKETLAB_UI_PERF_CANDIDATE" in config
    assert "qualificationCandidateBuild ? '1' : '0'" in config
    assert "!qualificationCandidateBuild" in main
    assert "if (typeof window !== 'undefined') {\n  captureOwnerClaimFromUrl();\n}" in main
    assert main.index("captureOwnerClaimFromUrl()") < main.index("!qualificationCandidateBuild")
    assert "VITE_POCKETLAB_UI_PERF_CANDIDATE=1" in script
    assert "VITE_POCKETLAB_PERF_TEST=1" in script


def test_prepared_runtime_probe_is_loopback_only():
    candidate = _module()
    source = MODULE.read_text(encoding="utf-8")
    assert "--prepared-runtime" in source
    assert 'HTTPConnection("127.0.0.1", CADDY_HTTP_LOCAL_PORT' in source
    assert candidate.CADDY_HTTP_LOCAL_PORT == 18444


def test_prepared_runtime_probe_retries_transient_caddy_restart(monkeypatch):
    candidate = _module()
    attempts = {"count": 0}

    class FakeConnection:
        def __init__(self, *_args, **_kwargs):
            pass

        def request(self, *_args, **_kwargs):
            return None

        def getresponse(self):
            attempts["count"] += 1
            if attempts["count"] < 3:
                raise ConnectionResetError("transient Caddy restart")
            return SimpleNamespace(status=200, read=lambda: b"ok")

        def close(self):
            return None

    monkeypatch.setattr(candidate.http.client, "HTTPConnection", FakeConnection)
    monkeypatch.setattr(candidate.time, "sleep", lambda _seconds: None)
    assert candidate.prepared_runtime_ready() is True
    assert attempts["count"] == 3


def test_candidate_server_handles_browser_disconnect_without_traceback():
    source = MODULE.read_text(encoding="utf-8")
    assert "except (BrokenPipeError, ConnectionResetError):" in source
    assert "PREPARED_RUNTIME_PROBE_ATTEMPTS = 20" in source
