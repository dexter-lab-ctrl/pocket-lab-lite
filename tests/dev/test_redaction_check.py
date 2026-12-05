from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "scripts" / "dev" / "lite" / "redaction_check.py"
sys.path.insert(0, str(CHECKER.parent))
import redaction_check  # noqa: E402


def _run_checker(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CHECKER), "--paths", str(path)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )


def _verified_test_profile(monkeypatch: pytest.MonkeyPatch, path: Path, content: str) -> None:
    payload = content.encode()
    monkeypatch.setitem(redaction_check.VERIFIED_THIRD_PARTY_SOURCE, "filename", path.name)
    monkeypatch.setitem(redaction_check.VERIFIED_THIRD_PARTY_SOURCE, "size", len(payload))
    monkeypatch.setitem(
        redaction_check.VERIFIED_THIRD_PARTY_SOURCE,
        "sha256",
        hashlib.sha256(payload).hexdigest(),
    )


def test_unknown_source_expression_remains_fail_closed(tmp_path: Path) -> None:
    path = tmp_path / "unknown.js"
    path.write_text("const cookie = x.value;\n", encoding="utf-8")

    result = _run_checker(path)

    assert result.returncode == 1
    assert "cookie" in result.stdout
    assert "synthetic" not in result.stdout


def test_verified_third_party_expression_is_classified_and_not_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = "const cookie=x.value;\n"
    path = tmp_path / "verified-bundle.js"
    path.write_text(content, encoding="utf-8")
    _verified_test_profile(monkeypatch, path, content)

    assert redaction_check.redaction_findings(path, content) == []
    assert redaction_check.verified_classification(path, content)


def test_modified_or_adjacent_secret_in_verified_source_is_not_exempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trusted = "const cookie=x.value;\n"
    path = tmp_path / "verified-bundle.js"
    _verified_test_profile(monkeypatch, path, trusted)
    path.write_text(
        trusted + "Cookie: session=synthetic-test-value\n",
        encoding="utf-8",
    )

    result = _run_checker(path)

    assert result.returncode == 1
    assert "cookie" in result.stdout
    assert "synthetic-test-value" not in result.stdout


def test_misleading_filename_does_not_bypass_unknown_provenance(tmp_path: Path) -> None:
    path = tmp_path / redaction_check.VERIFIED_THIRD_PARTY_SOURCE["filename"]
    path.write_text("const cookie=x.value;\n", encoding="utf-8")

    result = _run_checker(path)

    assert result.returncode == 1
    assert "cookie" in result.stdout


@pytest.mark.parametrize(
    "name,content,label",
    (
        ("cookie.txt", "Cookie: session=synthetic-test-value\n", "cookie"),
        ("set-cookie.txt", "Set-Cookie: session=synthetic-test-value; HttpOnly\n", "cookie"),
        ("storage.json", '{"Cookie": "session=synthetic-test-value"}\n', "cookie"),
        ("trace.har", '{"request": {"headers": [{"name": "Cookie", "value": "session=synthetic-test-value"}]}}\n', "cookie"),
        ("browser-storage.json", '{"cookies": [{"name": "session", "value": "synthetic-test-value"}]}\n', "browser-storage-cookie"),
        ("authorization.txt", "Authorization: synthetic-test-value\n", "authorization"),
        ("bearer.txt", "Bearer synthetic-test-value\n", "bearer"),
        ("private-key.txt", "-----BEGIN RSA PRIVATE KEY-----\n", "private-key"),
        ("nats.txt", "nats://synthetic-user:synthetic-pass@example\n", "nats-userinfo"),
        ("restic.txt", "RESTIC_PASSWORD=synthetic-test-value\n", "restic-password"),
        ("tailscale.txt", "tskey-synthetic-test-value\n", "tailscale-key"),
    ),
)
def test_genuine_secret_patterns_remain_blocking(
    tmp_path: Path, name: str, content: str, label: str
) -> None:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")

    result = _run_checker(path)

    assert result.returncode == 1
    assert label in result.stdout
    assert "synthetic-test-value" not in result.stdout


def test_redacted_cookie_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / "redacted.txt"
    path.write_text("Cookie: [REDACTED]\n", encoding="utf-8")

    result = _run_checker(path)

    assert result.returncode == 0
    assert "PASS" in result.stdout

    json_path = tmp_path / "redacted.json"
    json_path.write_text('{"Cookie": "[REDACTED]"}\n', encoding="utf-8")
    json_result = _run_checker(json_path)
    assert json_result.returncode == 0


def test_verified_source_classification_does_not_skip_other_patterns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    content = "const cookie=x.value;\nAuthorization: synthetic-test-value\n"
    path = tmp_path / "verified-bundle.js"
    _verified_test_profile(monkeypatch, path, "const cookie=x.value;\n")
    path.write_text(content, encoding="utf-8")

    result = _run_checker(path)

    assert result.returncode == 1
    assert "authorization" in result.stdout
    assert "synthetic-test-value" not in result.stdout
