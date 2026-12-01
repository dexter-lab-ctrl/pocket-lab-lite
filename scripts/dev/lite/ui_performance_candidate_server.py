#!/usr/bin/env python3
"""Serve an exact-branch Lite candidate through the fixed Caddy tunnel.

This server is qualification-only.  It binds to DEV-PC loopback, serves one
already-built ``dist`` tree, exposes a non-secret candidate manifest, and
proxies read-oriented ``/api/lite/*`` requests plus the explicitly allowlisted
System Health diagnosis/preflight/recovery writes to the isolated candidate
API.  Harness authority is never proxied through this server; the browser
bridge is a short-lived request header consumed by normal FastAPI authorization
on the isolated candidate.
"""
from __future__ import annotations

import argparse
import http.client
import json
import mimetypes
import os
import re
import signal
import ssl
import subprocess
import sys
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from security_assurance_runtime_tunnel import (  # noqa: E402
    CADDY_HTTP_LOCAL_PORT,
    RuntimeTunnelError,
    ui_performance_runtime_tunnel,
)


CANDIDATE_HOST = "127.0.0.1"
CANDIDATE_PORT = 18765
CANDIDATE_MANIFEST_PATH = "/__pocketlab_qualification__/candidate.json"
CANDIDATE_HEALTH_PATH = "/__pocketlab_qualification__/health"
CANDIDATE_CONTROL_PATH = "/__pocketlab_qualification__/baseline-control.html"
LIFECYCLE_SUMMARY_PATH = "/api/lite/lifecycle/summary"
BRIDGE_HEADER = "X-Pocket-Lab-Qualification-Bridge"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
RUNTIME_TRANSPORT_RE = re.compile(r"^[a-z][a-z0-9_-]{2,79}$")
MAX_BRIDGE_HEADER_BYTES = 4096
MAX_PROXY_RESPONSE_BYTES = 32 * 1024 * 1024
MAX_PROXY_REQUEST_BYTES = 64 * 1024
PREPARED_RUNTIME_PROBE_ATTEMPTS = 20
PREPARED_RUNTIME_PROBE_INTERVAL_SECONDS = 0.25
READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
DIAGNOSE_PATH_RE = re.compile(r"^/api/lite/system-health/incidents/health-[0-9a-f]{24}/diagnose$")
RECOVERY_WRITE_PATH_RE = re.compile(
    r"^/api/lite/system-health/incidents/health-[0-9a-f]{24}/(?:preflight|repair)$"
)
LIFECYCLE_REVIEW_PATH_RE = re.compile(
    r"^/api/lite/lifecycle/(?:preferences|boundary)/review$"
)
TRUSTED_LIFECYCLE_FIXTURE_ENV = "POCKETLAB_CANDIDATE_TRUSTED_LIFECYCLE_UI_FIXTURE"
HOP_BY_HOP_HEADERS = frozenset(
    {
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "transfer-encoding",
        "upgrade",
    }
)


class CandidateServerError(RuntimeError):
    """Raised when a candidate cannot be served fail-closed."""


def exact_source_commit(value: str | None = None) -> str:
    candidate = str(value or os.environ.get("LITE_PERF_SOURCE_COMMIT") or "").strip().lower()
    if not candidate:
        try:
            candidate = subprocess.check_output(
                ["git", "rev-parse", "HEAD"],
                cwd=REPO_ROOT,
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip().lower()
        except (OSError, subprocess.CalledProcessError) as exc:
            raise CandidateServerError("candidate_source_commit_unavailable") from exc
    if not SHA_RE.fullmatch(candidate) or candidate == "0" * 40:
        raise CandidateServerError("candidate_source_commit_invalid")
    return candidate


def candidate_manifest(source_commit: str) -> dict[str, Any]:
    commit = exact_source_commit(source_commit)
    runtime_transport = candidate_runtime_transport()
    return {
        "schema_version": "1.0.0",
        "source_commit": commit,
        "build_timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "performance_schema_version": "1.0.0",
        "qualification_surface": "devpc_candidate_loopback",
        "runtime_transport": runtime_transport,
        "trusted_lifecycle_ui_fixture": trusted_lifecycle_ui_fixture_enabled(),
        "browser_secret_persisted": False,
        "sanitized": True,
    }


def candidate_runtime_transport() -> str:
    """Return the explicit runtime transport represented by this candidate."""
    override = os.environ.get("POCKETLAB_CANDIDATE_RUNTIME_TRANSPORT", "").strip().lower()
    if override:
        if not RUNTIME_TRANSPORT_RE.fullmatch(override):
            raise CandidateServerError("candidate_runtime_transport_invalid")
        return override
    return (
        "ssh_loopback_to_isolated_phone_candidate"
        if os.environ.get("POCKETLAB_CANDIDATE_API_LOCAL_PORT")
        else "ssh_loopback_to_server_phone_caddy"
    )


def is_allowed_api_path(path: str) -> bool:
    parsed = urlsplit(str(path or ""))
    pathname = parsed.path
    if not pathname.startswith("/api/lite/"):
        return False
    # The direct-loopback harness namespace is never a browser-facing proxy.
    return not (pathname == "/api/lite/harness" or pathname.startswith("/api/lite/harness/"))


def is_allowed_candidate_write(path: str) -> bool:
    """Allow only bounded review/preflight writes in isolated candidate UI runs."""
    pathname = urlsplit(str(path or "")).path
    return bool(
        DIAGNOSE_PATH_RE.fullmatch(pathname)
        or RECOVERY_WRITE_PATH_RE.fullmatch(pathname)
        or LIFECYCLE_REVIEW_PATH_RE.fullmatch(pathname)
    )


def candidate_api_target() -> tuple[str, int, ssl.SSLContext | None]:
    """Resolve a loopback API target, failing closed for candidate mode."""
    raw_port = os.environ.get("POCKETLAB_CANDIDATE_API_LOCAL_PORT", "").strip()
    if not raw_port:
        return "http", CADDY_HTTP_LOCAL_PORT, None
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise CandidateServerError("candidate_api_port_invalid") from exc
    if not 1 <= port <= 65535:
        raise CandidateServerError("candidate_api_port_invalid")
    if os.environ.get("POCKETLAB_CANDIDATE_API_SCHEME", "").strip().casefold() != "https":
        raise CandidateServerError("candidate_api_tls_required")
    ca_file = Path(os.environ.get("POCKETLAB_CANDIDATE_API_CA_FILE", "").strip())
    if not ca_file.is_file() or ca_file.is_symlink():
        raise CandidateServerError("candidate_api_ca_unavailable")
    try:
        context = ssl.create_default_context(cafile=str(ca_file))
    except (OSError, ssl.SSLError) as exc:
        raise CandidateServerError("candidate_api_ca_invalid") from exc
    return "https", port, context


def candidate_api_mode_enabled() -> bool:
    return bool(os.environ.get("POCKETLAB_CANDIDATE_API_LOCAL_PORT", "").strip())


def trusted_lifecycle_ui_fixture_enabled() -> bool:
    """Enable only the explicit physical UI fixture, never by default."""
    return os.environ.get(TRUSTED_LIFECYCLE_FIXTURE_ENV, "").strip() == "1"


def safe_dist_file(dist_root: Path, request_path: str) -> Path | None:
    parsed = urlsplit(str(request_path or "/"))
    relative = parsed.path.lstrip("/") or "index.html"
    if "\\" in relative or "\x00" in relative:
        return None
    root = dist_root.resolve()
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if candidate.is_symlink() or not candidate.is_file():
        return None
    return candidate


def _json_bytes(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def trusted_lifecycle_ui_fixture_payload() -> dict[str, Any]:
    """Return sanitized review-only state for protected physical UI presentation."""
    return {
        "schema_version": 1,
        "registry_revision": "qualification-fixture-registry",
        "preferences": {"revision": 7, "profile": "notify", "updated_at": "2026-01-01T00:00:00Z"},
        "enterprise_managed": False,
        "owner_authority": True,
        "boundary_revision": 11,
        "authority_epoch": 4,
        "capabilities": [
            {"id": "lifecycle.release.verify", "version": 1},
            {"id": "lifecycle.policy.review", "version": 1},
        ],
        "revisions": {"fixture": "trusted-lifecycle-ui"},
        "assessment": {"impact": "UX", "reasons": ["fixture state"], "added": [], "removed": [], "changed": [], "execution_eligible": False},
        "services": [],
        "can_record_consent": True,
        "grants": [{
            "grant_id": "a" * 32,
            "purpose": "release-reconciler",
            "capability_id": "lifecycle.release.verify",
            "capability_version": 1,
            "expires_at": "2099-01-01T00:00:00Z",
            "delegation_id": "fixture-delegation",
            "channel": "stable",
            "scope": {"targets": ["staged_release"], "data": ["release_evidence"]},
            "category": "release",
            "status": "within_recorded_boundary",
        }],
        "audit": [],
        "release_trust": {
            "state": "historical_evidence",
            "reason_code": "fixture_historical_evidence",
            "installed_tag": "qualification-fixture",
            "historical_identity_verified": True,
            "receipt": {
                "release_tag": "qualification-fixture",
                "checked_at": "2026-01-01T00:00:00Z",
                "expires": "2099-01-01T00:00:00Z",
                "authenticity": "verified",
                "integrity": "verified",
                "provenance": "verified",
                "compatibility": "verified",
                "impact": "UX",
            },
            "history": [],
            "transitions": [],
            "configuration_state": "configured",
            "current_review_eligible": True,
            "fresh_verification": False,
        },
        "effective_execution": {"software": False, "policy": False, "delegated": False},
        "execution_eligible": False,
        "sanitized": True,
        "qualification_fixture": True,
    }


def trusted_lifecycle_ui_fixture_review() -> dict[str, Any]:
    return {
        # This endpoint is used only by the non-mutating physical UI
        # presentation lane.  Returning an operation purpose here would make
        # the production component request a passkey step-up before the
        # qualifier can exercise and cancel the review surface.  The fixture
        # must remain review-only; real operation authorization is qualified
        # through the live backend owner path instead.
        "execution_eligible": False,
        "confirmation_required": True,
        "scope": None,
        "sanitized": True,
        "qualification_fixture": True,
    }


def baseline_control_html(source_commit: str) -> bytes:
    commit = exact_source_commit(source_commit)
    html = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="pocketlab-candidate-sha" content="{commit}">
<title>Pocket Lab Android baseline control</title>
<style>
html,body{{margin:0;min-height:100%;background:#fff;color:#111;font:16px system-ui,sans-serif}}
main{{min-height:100vh;display:grid;place-items:center}}
</style>
</head>
<body>
<main data-pocketlab-baseline-control="true" aria-label="Pocket Lab Android baseline control">baseline</main>
</body>
</html>"""
    return html.encode("utf-8")


class CandidateRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "PocketLabLiteCandidate/1.0"

    @property
    def dist_root(self) -> Path:
        return self.server.dist_root  # type: ignore[attr-defined]

    @property
    def source_commit(self) -> str:
        return self.server.source_commit  # type: ignore[attr-defined]

    def log_message(self, _format: str, *_args: object) -> None:
        # Do not log request paths or headers.  Qualification browser headers
        # are deliberately process-only and must not enter terminal evidence.
        return

    def _send_bytes(self, status: int, body: bytes, *, content_type: str, cache_control: str = "no-store") -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache_control)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Pocket-Lab-Candidate-SHA", self.source_commit)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # A browser may close a qualification tab while a response is in
            # flight.  This is not a candidate/runtime failure and must not
            # produce a noisy traceback or alter the measured interaction.
            return

    def _send_error_json(self, status: int, reason: str) -> None:
        self._send_bytes(status, _json_bytes({"status": "error", "reason": reason, "sanitized": True}), content_type="application/json")

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Allow", "GET, HEAD, OPTIONS, POST")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_HEAD(self) -> None:  # noqa: N802
        self._dispatch()

    def do_GET(self) -> None:  # noqa: N802
        self._dispatch()

    def do_POST(self) -> None:  # noqa: N802
        if self.command != "POST" or not candidate_api_mode_enabled() or not is_allowed_candidate_write(self.path):
            self._send_error_json(405, "candidate_write_not_qualified")
            return
        length = self.headers.get("Content-Length", "")
        try:
            body_length = int(length)
        except ValueError:
            self._send_error_json(400, "candidate_request_length_invalid")
            return
        if body_length < 0 or body_length > MAX_PROXY_REQUEST_BYTES:
            self._send_error_json(413, "candidate_request_too_large")
            return
        try:
            body = self.rfile.read(body_length)
        except OSError:
            self._send_error_json(400, "candidate_request_body_unavailable")
            return
        if trusted_lifecycle_ui_fixture_enabled() and LIFECYCLE_REVIEW_PATH_RE.fullmatch(urlsplit(self.path).path):
            self._send_bytes(200, _json_bytes(trusted_lifecycle_ui_fixture_review()), content_type="application/json")
            return
        self._proxy_api(body=body)

    do_PUT = do_POST
    do_PATCH = do_POST
    do_DELETE = do_POST

    def _dispatch(self) -> None:
        path = urlsplit(self.path).path
        if path == CANDIDATE_MANIFEST_PATH:
            self._send_bytes(200, _json_bytes(candidate_manifest(self.source_commit)), content_type="application/json")
            return
        if path == CANDIDATE_HEALTH_PATH:
            self._send_bytes(200, _json_bytes({"status": "ready", "source_commit": self.source_commit, "sanitized": True}), content_type="application/json")
            return
        if path == CANDIDATE_CONTROL_PATH:
            self._send_bytes(200, baseline_control_html(self.source_commit), content_type="text/html; charset=utf-8")
            return
        if trusted_lifecycle_ui_fixture_enabled() and path == LIFECYCLE_SUMMARY_PATH:
            self._send_bytes(200, _json_bytes(trusted_lifecycle_ui_fixture_payload()), content_type="application/json")
            return
        if path == "/api/lite/harness" or path.startswith("/api/lite/harness/"):
            self._send_error_json(404, "browser_harness_route_not_available")
            return
        if is_allowed_api_path(self.path):
            self._proxy_api()
            return
        if path.startswith("/api/"):
            self._send_error_json(404, "candidate_api_route_not_available")
            return
        self._serve_static()

    def _proxy_api(self, *, body: bytes | None = None) -> None:
        bridge = self.headers.get(BRIDGE_HEADER, "")
        if len(bridge.encode("utf-8", "ignore")) > MAX_BRIDGE_HEADER_BYTES or "\r" in bridge or "\n" in bridge:
            self._send_error_json(400, "qualification_bridge_invalid")
            return

        headers = {"Accept": self.headers.get("Accept", "application/json")[:256]}
        # Safe-read requests use a non-secret nonce to distinguish a live
        # backend response from a service-worker/HTTP-cache response. The
        # candidate proxy must preserve that transport contract end to end;
        # otherwise the browser correctly falls back to its saved snapshot
        # even when the isolated backend returned current evidence.
        for name in ("Cache-Control", "If-None-Match", "Last-Event-ID", "X-PocketLab-Read-Nonce"):
            value = self.headers.get(name)
            if value:
                headers[name] = value[:512]
        if bridge:
            headers[BRIDGE_HEADER] = bridge
        if body is not None:
            headers["Content-Type"] = self.headers.get("Content-Type", "application/json")[:128]
            headers["Content-Length"] = str(len(body))
        connection: http.client.HTTPConnection | http.client.HTTPSConnection | None = None
        try:
            scheme, port, context = candidate_api_target()
            if scheme == "https":
                assert context is not None
                connection = http.client.HTTPSConnection("127.0.0.1", port, timeout=20, context=context)
            else:
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
            connection.request(self.command, self.path, body=body, headers=headers)
            response = connection.getresponse()
            # The physical System Health browser lane pauses the isolated NATS
            # tunnel so the real worker recovery owner observes a disconnected
            # consumer. Signal the parent only after the candidate API has
            # durably admitted the repair (202); the parent then resumes that
            # same owned tunnel before the browser receives its response.
            # This marker is run-local, contains no request data, and is never
            # served or logged.
            if self.command == "POST" and response.status == 202 and urlsplit(self.path).path.endswith("/repair"):
                signal_path = os.environ.get("POCKETLAB_CANDIDATE_BROWSER_RECOVERY_SIGNAL_FILE", "").strip()
                if signal_path:
                    marker = Path(signal_path)
                    if marker.is_absolute() and not marker.is_symlink():
                        try:
                            marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                            marker.write_text("repair_seen\n", encoding="utf-8")
                        except OSError:
                            self._send_error_json(503, "candidate_recovery_coordination_unavailable")
                            return
            self.send_response(response.status, response.reason)
            for name, value in response.getheaders():
                if name.casefold() in HOP_BY_HOP_HEADERS:
                    continue
                if name.casefold() in {"set-cookie", "location"}:
                    # The candidate never adopts remote cookies or redirects.
                    continue
                self.send_header(name, value)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Pocket-Lab-Candidate-SHA", self.source_commit)
            self.end_headers()
            if self.command != "HEAD":
                remaining = 0
                while True:
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    remaining += len(chunk)
                    if remaining > MAX_PROXY_RESPONSE_BYTES:
                        raise CandidateServerError("candidate_api_response_too_large")
                    self.wfile.write(chunk)
        except (CandidateServerError, OSError, http.client.HTTPException):
            if not self.wfile.closed:
                try:
                    self._send_error_json(502, "candidate_runtime_unavailable")
                except OSError:
                    pass
        finally:
            if connection is not None:
                connection.close()

    def _serve_static(self) -> None:
        file_path = safe_dist_file(self.dist_root, self.path)
        if file_path is None:
            parsed = urlsplit(self.path)
            if parsed.path.startswith("/__pocketlab_qualification__/"):
                self._send_error_json(404, "candidate_qualification_route_not_available")
                return
            file_path = safe_dist_file(self.dist_root, "/index.html")
        if file_path is None:
            self._send_error_json(503, "candidate_dist_unavailable")
            return
        try:
            body = file_path.read_bytes()
        except OSError:
            self._send_error_json(503, "candidate_dist_unavailable")
            return
        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        cache_control = "no-store" if file_path.name == "index.html" else "public, max-age=0, must-revalidate"
        self._send_bytes(200, body, content_type=content_type, cache_control=cache_control)


def serve_candidate(dist_dir: Path, source_commit: str) -> None:
    root = dist_dir.resolve()
    index = root / "index.html"
    if not root.is_dir() or not index.is_file():
        raise CandidateServerError("candidate_dist_unavailable")
    html = index.read_text(encoding="utf-8")
    marker = f'name="pocketlab-candidate-sha" content="{source_commit}"'
    if marker not in html:
        raise CandidateServerError("candidate_dist_sha_mismatch")
    candidate_api_target()

    server = ThreadingHTTPServer((CANDIDATE_HOST, CANDIDATE_PORT), CandidateRequestHandler)
    server.dist_root = root  # type: ignore[attr-defined]
    server.source_commit = source_commit  # type: ignore[attr-defined]
    print(
        json.dumps(
            {
                "status": "READY",
                "bind": f"{CANDIDATE_HOST}:{CANDIDATE_PORT}",
                "source_commit": source_commit,
                "runtime_transport": candidate_runtime_transport(),
                "browser_secret_persisted": False,
                "sanitized": True,
            },
            sort_keys=True,
        ),
        flush=True,
    )
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


def prepared_runtime_ready() -> bool:
    """Return whether the controller-owned loopback Caddy forward is ready."""
    for attempt in range(PREPARED_RUNTIME_PROBE_ATTEMPTS):
        connection = http.client.HTTPConnection("127.0.0.1", CADDY_HTTP_LOCAL_PORT, timeout=2)
        try:
            connection.request("GET", "/health", headers={"Accept": "application/json"})
            response = connection.getresponse()
            response.read()
            if response.status == 200:
                return True
        except (OSError, http.client.HTTPException):
            pass
        finally:
            connection.close()
        if attempt + 1 < PREPARED_RUNTIME_PROBE_ATTEMPTS:
            time.sleep(PREPARED_RUNTIME_PROBE_INTERVAL_SECONDS)
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist-dir", default=str(REPO_ROOT / "dist"))
    parser.add_argument("--source-commit", default="")
    parser.add_argument(
        "--prepared-runtime",
        action="store_true",
        help="Use an already-running repository-owned loopback Caddy forward.",
    )
    parser.add_argument(
        "--candidate-api",
        action="store_true",
        help="Use the explicitly configured isolated HTTPS candidate API instead of Caddy.",
    )
    args = parser.parse_args(argv)

    # The shell wrapper owns this process and may need to terminate it during
    # qualification cleanup.  Convert SIGTERM into the same controlled path as
    # Ctrl-C so the context manager always tears down its SSH tunnel and state
    # file instead of orphaning a loopback forward.
    def _graceful_termination(_signum: int, _frame: Any) -> None:
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, _graceful_termination)
    try:
        commit = exact_source_commit(args.source_commit)
        if args.prepared_runtime and args.candidate_api:
            raise CandidateServerError("candidate_runtime_modes_conflict")
        if args.candidate_api:
            if not candidate_api_mode_enabled():
                raise CandidateServerError("candidate_api_target_missing")
            serve_candidate(Path(args.dist_dir), commit)
        elif args.prepared_runtime:
            if not prepared_runtime_ready():
                raise CandidateServerError("candidate_runtime_tunnel_unavailable")
            serve_candidate(Path(args.dist_dir), commit)
        else:
            with ui_performance_runtime_tunnel():
                serve_candidate(Path(args.dist_dir), commit)
    except KeyboardInterrupt:
        return 0
    except (CandidateServerError, RuntimeTunnelError) as exc:
        print(f"[ui-performance-candidate] ERROR {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
