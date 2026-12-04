#!/usr/bin/env python3
"""Run MkDocs for one Playwright invocation without sharing its site output."""

from __future__ import annotations

import os
from pathlib import Path
import signal
import subprocess
import sys


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
sys.path.insert(0, str(SCRIPT_DIR))
import docs_scratch_lifecycle as lifecycle  # noqa: E402


def _quoted_yaml_path(path: Path) -> str:
    # JSON strings are valid YAML scalars and preserve WSL paths containing
    # spaces without depending on a second YAML implementation here.
    import json

    return json.dumps(str(path))


def _prepare_run_config(run_root: Path) -> Path:
    source = REPO_ROOT / "mkdocs.yml"
    text = source.read_text(encoding="utf-8")
    replacements = {
        "docs_dir: docs": f"docs_dir: {_quoted_yaml_path(REPO_ROOT / 'docs')}",
        "site_dir: site": f"site_dir: {_quoted_yaml_path(run_root / 'site')}",
        "custom_dir: docs/overrides": f"custom_dir: {_quoted_yaml_path(REPO_ROOT / 'docs' / 'overrides')}",
        "scripts/docs/hooks/release_inventory.py": _quoted_yaml_path(
            REPO_ROOT / "scripts/docs/hooks/release_inventory.py"
        ),
    }
    for old, new in replacements.items():
        if text.count(old) != 1:
            raise RuntimeError(f"MkDocs configuration boundary is not stable: {old}")
        text = text.replace(old, new)
    target = run_root / "mkdocs.yml"
    target.write_text(text, encoding="utf-8")
    target.chmod(0o600)
    return target


def main() -> int:
    manifest_value = os.environ.get("POCKETLAB_DOCS_RUN_MANIFEST", "").strip()
    run_root_value = os.environ.get("POCKETLAB_DOCS_RUN_SCRATCH", "").strip()
    manifest = Path(manifest_value).resolve() if manifest_value else None
    run_root = Path(run_root_value).resolve() if run_root_value else None

    command_config = REPO_ROOT / "mkdocs.yml"
    if manifest is not None:
        if run_root is None:
            raise SystemExit("POCKETLAB_DOCS_RUN_SCRATCH is required with a lifecycle manifest")
        command_config = _prepare_run_config(run_root)

    python = (
        os.environ.get("POCKETLAB_DOCS_PYTHON")
        or os.environ.get("POCKETLAB_DEV_PYTHON")
        or os.environ.get("PYTHON")
        or sys.executable
    )
    address = os.environ.get("POCKETLAB_DOCS_DEV_ADDR", "127.0.0.1:8001")
    command = [
        python,
        "-m",
        "mkdocs",
        "serve",
        "--strict",
        "--dev-addr",
        address,
        "--config-file",
        str(command_config),
    ]

    log_handle = None
    if run_root is not None:
        diagnostics = run_root / "diagnostics"
        diagnostics.mkdir(mode=0o700, parents=True, exist_ok=True)
        log_handle = (diagnostics / "mkdocs.log").open("ab")

    child = subprocess.Popen(
        command,
        cwd=REPO_ROOT,
        env=os.environ.copy(),
        stdin=subprocess.DEVNULL,
        stdout=log_handle or None,
        stderr=subprocess.STDOUT if log_handle else None,
        start_new_session=True,
    )
    if manifest is not None:
        try:
            lifecycle.register_process(manifest, role="mkdocs", pid=child.pid)
        except BaseException:
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                child.wait()
            if log_handle is not None:
                log_handle.close()
            raise

    def forward(signum: int, _frame) -> None:
        if child.poll() is None:
            identity = lifecycle._process_identity(child.pid)
            if identity and identity.get("identity_reliable") and identity.get("process_group_id") == child.pid:
                os.killpg(child.pid, signum)
            else:
                child.send_signal(signum)

    previous = {}
    for signum in (signal.SIGINT, signal.SIGTERM):
        previous[signum] = signal.signal(signum, forward)
    try:
        return child.wait()
    finally:
        for signum, handler in previous.items():
            signal.signal(signum, handler)
        if log_handle is not None:
            log_handle.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, lifecycle.LifecycleSafetyError) as exc:
        print(f"ERROR MkDocs lifecycle: {exc}", file=sys.stderr)
        raise SystemExit(2)
