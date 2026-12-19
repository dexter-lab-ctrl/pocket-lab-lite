"""Controlled managed HTTP behavior; no real network or external producer."""
from __future__ import annotations

import io
from pathlib import Path
import sys
import urllib.error

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import documentation_security_tools as tools


class Response(io.BytesIO):
    def __init__(self, value, length=None):
        super().__init__(value)
        self.headers = {} if length is None else {"Content-Length": str(length)}


class Opener:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        outcome = next(self.outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def http_error(code, wait=None):
    headers = {} if wait is None else {"Retry-After": str(wait)}
    return urllib.error.HTTPError("https://pypi.org/pypi/a/1/json", code, "", headers, io.BytesIO())


def install(monkeypatch, outcomes):
    opener = Opener(outcomes)
    waits = []
    monkeypatch.setattr(tools.urllib.request, "build_opener", lambda *args: opener)
    monkeypatch.setattr(tools.time, "sleep", waits.append)
    return opener, waits


def test_managed_429_then_success_without_bearer(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "fixture-not-a-real-token")
    opener, waits = install(monkeypatch, [http_error(429, 3), Response(b"{}", 2)])
    data = tools.request("https://api.github.com/repos/a/b/releases/tags/v1",
                         max_bytes=20, managed_deadline=tools.time.monotonic() + 60)
    assert data == b"{}"
    assert waits == [3.0]
    assert all(req.get_header("Authorization") is None for req, _ in opener.requests)


@pytest.mark.parametrize("code,wait", [(401, None), (404, None), (429, 60)])
def test_managed_nonretryable_response(monkeypatch, code, wait):
    opener, waits = install(monkeypatch, [http_error(code, wait)])
    with pytest.raises(ValueError, match="P4_MANAGED_NETWORK_REJECTED"):
        tools.request("https://pypi.org/pypi/a/1/json", max_bytes=20,
                      managed_deadline=tools.time.monotonic() + 60)
    assert len(opener.requests) == 1 and waits == []


def test_managed_retry_exhaustion(monkeypatch):
    opener, waits = install(monkeypatch, [http_error(503), http_error(503), http_error(503)])
    with pytest.raises(ValueError, match="P4_MANAGED_NETWORK_RETRY_EXHAUSTED"):
        tools.request("https://pypi.org/pypi/a/1/json", max_bytes=20,
                      managed_deadline=tools.time.monotonic() + 60)
    assert len(opener.requests) == 3 and waits == [1.0, 2.0]


def test_managed_deadline_prevents_retry(monkeypatch):
    opener, waits = install(monkeypatch, [http_error(429, 10)])
    with pytest.raises(ValueError, match="P4_MANAGED_NETWORK_DEADLINE"):
        tools.request("https://pypi.org/pypi/a/1/json", max_bytes=20,
                      managed_deadline=tools.time.monotonic() + 5)
    assert len(opener.requests) == 1 and waits == []


def test_managed_partial_restarts_not_appends(monkeypatch, tmp_path):
    opener, waits = install(monkeypatch, [Response(b"ab", 4), Response(b"wxyz", 4)])
    target = tmp_path / "asset"
    tools.download_file("https://github.com/a/b/releases/download/v1/asset",
                        target, max_bytes=8, expected_bytes=4,
                        managed_deadline=tools.time.monotonic() + 60)
    assert target.read_bytes() == b"wxyz"
    assert not target.with_name("asset.part").exists()
    assert len(opener.requests) == 2 and waits == [1.0]


def test_managed_oversize_fails_without_retry(monkeypatch, tmp_path):
    opener, waits = install(monkeypatch, [Response(b"12345", 5)])
    target = tmp_path / "asset"
    with pytest.raises(ValueError, match="P4_CACHE_DOWNLOAD_LIMIT"):
        tools.download_file("https://github.com/a/b/releases/download/v1/asset",
                            target, max_bytes=4, expected_bytes=4,
                            managed_deadline=tools.time.monotonic() + 60)
    assert not target.exists() and len(opener.requests) == 1 and waits == []


@pytest.mark.parametrize("url", ["http://pypi.org/pypi/a/1/json",
                                  "https://evil.invalid/pypi/a/1/json",
                                  "https://pypi.org@evil.invalid/pypi/a/1/json"])
def test_managed_unapproved_destination(monkeypatch, url):
    opener, waits = install(monkeypatch, [])
    with pytest.raises(ValueError, match="P4_MANAGED_NETWORK_DESTINATION_DENIED"):
        tools.request(url, max_bytes=20, managed_deadline=tools.time.monotonic() + 60)
    assert opener.requests == [] and waits == []


def test_managed_redirect_policy():
    req = tools.urllib.request.Request("https://github.com/a/b/releases/download/v1/asset")
    redirect = tools._ManagedRedirect(True)
    with pytest.raises(ValueError, match="P4_MANAGED_NETWORK_REDIRECT_DENIED"):
        redirect.redirect_request(req, None, 302, "", {}, "https://evil.invalid/asset")
    allowed = redirect.redirect_request(req, None, 302, "", {},
        "https://release-assets.githubusercontent.com/asset?fixture=1")
    assert allowed.full_url.startswith("https://release-assets.githubusercontent.com/")
    with pytest.raises(ValueError, match="P4_MANAGED_NETWORK_REDIRECT_DENIED"):
        tools._ManagedRedirect(False).redirect_request(req, None, 302, "", {},
            "https://release-assets.githubusercontent.com/asset")


def test_release_asset_url_bound_to_repository_tag_and_name():
    spec = {"repository": "a/b", "tag": "v1"}
    asset = {"name": "asset.tar.gz",
             "browser_download_url": "https://github.com/a/b/releases/download/v1/asset.tar.gz"}
    assert tools._managed_asset_url(spec, asset) == asset["browser_download_url"]
    asset["browser_download_url"] = "https://github.com/other/b/releases/download/v1/asset.tar.gz"
    with pytest.raises(ValueError, match="P4_MANAGED_NETWORK_DESTINATION_DENIED"):
        tools._managed_asset_url(spec, asset)
