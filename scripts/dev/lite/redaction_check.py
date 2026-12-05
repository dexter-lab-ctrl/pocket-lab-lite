#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import re
from pathlib import Path

PATTERNS = {
    "authorization": re.compile(r"Authorization\s*[:=]\s*(?!\[REDACTED\])\S+", re.I),
    "bearer": re.compile(r"Bearer\s+(?!\[REDACTED\])[A-Za-z0-9._~+/=-]{8,}", re.I),
    "private-key": re.compile(r"-----BEGIN [^-]+PRIVATE KEY-----", re.I),
    "nats-userinfo": re.compile(r"nats://[^\s/@:]+:[^\s/@]+@", re.I),
    "restic-password": re.compile(r"RESTIC_PASSWORD\s*[:=]\s*(?!\[REDACTED\])\S+", re.I),
    "tailscale-key": re.compile(r"tskey-[A-Za-z0-9_-]+", re.I),
    "cookie": re.compile(
        r"[\"']?(?:Set-)?Cookie[\"']?\s*[:=]\s*(?![\"']?\[REDACTED\])\S+",
        re.I,
    ),
}
TEXT_SUFFIXES = {".md", ".json", ".txt", ".xml", ".html", ".har", ".js", ".jsx", ".ts", ".tsx", ".yml", ".yaml"}
STRUCTURED_SUFFIXES = {".json", ".har"}

# SchemaSpy ships pinned third-party frontend resources. They are not generated
# Pocket Lab content and can contain benign security-related identifiers such
# as Cookie, token, or password inside framework/library implementation code.
# Keep this exclusion exact and path-scoped so generated SchemaSpy HTML, JSON,
# XML, diagrams, and other Pocket Lab-owned outputs remain redaction-scanned.
VENDORED_SCHEMASPY_PREFIXES = (
    "docs/generated/schemaspy/bower/",
    "docs/generated/schemaspy/fonts/",
)

# Playwright's trace viewer is a locked development dependency, not Pocket Lab
# network/session evidence.  One implementation expression in the verified
# 1.60.0 bundle is shaped like ``cookie=x.value`` and is not a cookie value.
# Bind the narrowly handled expression to the exact dependency bytes so a
# renamed, modified, copied, or otherwise unverified file remains scanned.
VERIFIED_THIRD_PARTY_SOURCE = {
    "name": "playwright-core@1.60.0 trace viewer default settings bundle",
    "filename": "defaultSettingsView-D31xz8zv.js",
    "size": 649_133,
    "sha256": "89918f149a8f31f3f0931be88224ce73991c11b328aaf96f6c8553af243d36f1",
}
VERIFIED_THIRD_PARTY_EXPRESSION = re.compile(
    r"(?<![A-Za-z0-9_$])cookie\s*=\s*x\.value(?![A-Za-z0-9_$])",
    re.I,
)
STRUCTURED_COOKIE_HEADER = re.compile(
    r"""
    (?:
        [\"']name[\"']\s*:\s*[\"'](?:Set-)?Cookie[\"']\s*,\s*
        [\"']value[\"']\s*:\s*[\"'](?!\[REDACTED\])[^\"']+[\"']
        |
        [\"']value[\"']\s*:\s*[\"'](?!\[REDACTED\])[^\"']+[\"']\s*,\s*
        [\"']name[\"']\s*:\s*[\"'](?:Set-)?Cookie[\"']
    )
    """,
    re.I | re.X,
)
STRUCTURED_BROWSER_STORAGE_COOKIE = re.compile(
    r"""
    [\"']cookies[\"']\s*:\s*\[
    (?:(?!\{).)*\{
    (?:
        [^{}]{0,400}[\"']name[\"']\s*:\s*[\"'][^\"']+[\"']
        [^{}]{0,400}[\"']value[\"']\s*:\s*[\"'](?!\[REDACTED\])[^\"']+[\"']
        |
        [^{}]{0,400}[\"']value[\"']\s*:\s*[\"'](?!\[REDACTED\])[^\"']+[\"']
        [^{}]{0,400}[\"']name[\"']\s*:\s*[\"'][^\"']+[\"']
    )
    """,
    re.I | re.X,
)


def files_for(path: Path):
    if not path.exists():
        return
    if path.is_file():
        yield path
        return
    for item in path.rglob("*"):
        if item.is_file() and item.suffix.lower() in TEXT_SUFFIXES and item.stat().st_size <= 10_000_000:
            yield item


def _verified_third_party_source(file: Path) -> bool:
    """Return true only for the exact locked third-party source bytes."""
    if file.name != VERIFIED_THIRD_PARTY_SOURCE["filename"]:
        return False
    try:
        if file.stat().st_size != VERIFIED_THIRD_PARTY_SOURCE["size"]:
            return False
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
    except OSError:
        return False
    return digest == VERIFIED_THIRD_PARTY_SOURCE["sha256"]


def _normalized_text(file: Path, text: str) -> tuple[str, bool]:
    """Mask only the verified source expression; retain every other match."""
    if not _verified_third_party_source(file):
        return text, False
    normalized, count = VERIFIED_THIRD_PARTY_EXPRESSION.subn(
        "[verified-third-party-source-expression]",
        text,
    )
    return normalized, bool(count)


def redaction_findings(file: Path, text: str | None = None) -> list[str]:
    """Return matched labels while preserving fail-closed unknown handling."""
    if text is None:
        text = file.read_text(encoding="utf-8", errors="ignore")
    normalized, _ = _normalized_text(file, text)
    findings = [label for label, pattern in PATTERNS.items() if pattern.search(normalized)]
    if file.suffix.lower() in STRUCTURED_SUFFIXES:
        if STRUCTURED_COOKIE_HEADER.search(normalized) and "cookie" not in findings:
            findings.append("cookie")
        if STRUCTURED_BROWSER_STORAGE_COOKIE.search(normalized):
            findings.append("browser-storage-cookie")
    return findings


def verified_classification(file: Path, text: str | None = None) -> str | None:
    """Describe a verified source classification without exposing file content."""
    if text is None:
        text = file.read_text(encoding="utf-8", errors="ignore")
    _, matched = _normalized_text(file, text)
    if matched:
        return VERIFIED_THIRD_PARTY_SOURCE["name"]
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--paths", nargs="+", required=True)
    args = parser.parse_args()
    failures = []
    classifications = []
    for raw in args.paths:
        for file in files_for(Path(raw)):
            relative = file.as_posix().lstrip("./")
            if relative.startswith(VENDORED_SCHEMASPY_PREFIXES):
                continue

            text = file.read_text(encoding="utf-8", errors="ignore")
            classification = verified_classification(file, text)
            if classification:
                classifications.append(f"{file}: {classification}")
            for label in redaction_findings(file, text):
                failures.append(f"{file}: {label}")
    if failures:
        print("Forbidden secret-like material detected:")
        for failure in failures:
            print(" -", failure)
        return 1
    for classification in classifications:
        print("INFO verified third-party source classification:", classification)
    print("PASS generated Lite documentation/test evidence contains no forbidden secret patterns")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
