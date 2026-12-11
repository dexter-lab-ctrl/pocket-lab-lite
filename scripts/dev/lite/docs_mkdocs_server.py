#!/usr/bin/env python3
"""Run MkDocs for one Playwright invocation without sharing its site output."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import re
import signal
import subprocess
import sys


SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[2]
sys.path.insert(0, str(SCRIPT_DIR))
import docs_scratch_lifecycle as lifecycle  # noqa: E402


def _set_parent_death_signal() -> None:
    """Terminate the detached MkDocs child if its owned launcher disappears."""

    if not sys.platform.startswith("linux"):
        return
    libc = ctypes.CDLL(None, use_errno=True)
    # PR_SET_PDEATHSIG prevents a Playwright hard-abort from orphaning the
    # separate MkDocs process group beyond the child-session supervisor.
    if libc.prctl(1, signal.SIGTERM, 0, 0, 0) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))


def _quoted_yaml_path(path: Path) -> str:
    # JSON strings are valid YAML scalars and preserve WSL paths containing
    # spaces without depending on a second YAML implementation here.
    import json

    return json.dumps(str(path))


def _replace_yaml_scalar(text: str, *, key: str, expected: str, replacement: str) -> str:
    pattern = re.compile(
        rf"(?m)^(?P<indent>[ \t]*){re.escape(key)}:[ \t]*{re.escape(expected)}[ \t]*$"
    )
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise RuntimeError(f"MkDocs configuration boundary is not stable: {key}: {expected}")
    match = matches[0]
    line = f"{match.group('indent')}{key}: {replacement}"
    return text[: match.start()] + line + text[match.end() :]


def _replace_hook_path(text: str, replacement: str) -> str:
    pattern = re.compile(
        r"(?m)^(?P<indent>[ \t]*)-[ \t]*scripts/docs/hooks/release_inventory\.py[ \t]*$"
    )
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise RuntimeError("MkDocs configuration hook boundary is not stable")
    match = matches[0]
    line = f"{match.group('indent')}- {replacement}"
    return text[: match.start()] + line + text[match.end() :]


def _prepare_run_config(run_root: Path) -> Path:
    source = REPO_ROOT / "mkdocs.yml"
    text = source.read_text(encoding="utf-8")
    text = _replace_yaml_scalar(
        text,
        key="docs_dir",
        expected="docs",
        replacement=_quoted_yaml_path(REPO_ROOT / "docs"),
    )
    text = _replace_yaml_scalar(
        text,
        key="site_dir",
        expected="site",
        replacement=_quoted_yaml_path(run_root / "site"),
    )
    text = _replace_yaml_scalar(
        text,
        key="custom_dir",
        expected="docs/overrides",
        replacement=_quoted_yaml_path(REPO_ROOT / "docs" / "overrides"),
    )
    text = _replace_hook_path(
        text,
        _quoted_yaml_path(REPO_ROOT / "scripts/docs/hooks/release_inventory.py"),
    )
    target = run_root / "mkdocs.yml"
    target.write_text(text, encoding="utf-8")
    target.chmod(0o600)
    return target


def main() -> int:
    manifest_value = os.environ.get("POCKETLAB_DOCS_RUN_MANIFEST", "").strip()
    run_root_value = os.environ.get("POCKETLAB_DOCS_RUN_SCRATCH", "").strip()
    manifest = Path(manifest_value).absolute() if manifest_value else None
    run_root = Path(run_root_value).absolute() if run_root_value else None

    if manifest is not None and run_root is None:
        raise SystemExit("POCKETLAB_DOCS_RUN_SCRATCH is required with a lifecycle manifest")
    if run_root is not None:
        run_root = lifecycle._real_directory(run_root, create=False)
        if manifest is not None:
            manifest_data = lifecycle._read_manifest(manifest)
            if Path(str(manifest_data["owned_scratch_path"])).resolve() != run_root:
                raise lifecycle.LifecycleSafetyError("MkDocs scratch path does not match its manifest")
        command_config = _prepare_run_config(run_root)
    else:
        command_config = REPO_ROOT / "mkdocs.yml"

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
        diagnostics_value = os.environ.get("POCKETLAB_DOCS_RUN_DIAGNOSTICS", "").strip()
        diagnostics = Path(diagnostics_value).absolute() if diagnostics_value else run_root / "diagnostics"
        if manifest is not None:
            expected_diagnostics = Path(str(manifest_data["persistent_diagnostics_path"])).resolve()
            if diagnostics.resolve() != expected_diagnostics:
                raise lifecycle.LifecycleSafetyError("MkDocs diagnostics path does not match its manifest")
        if diagnostics.is_symlink():
            raise lifecycle.LifecycleSafetyError("MkDocs diagnostics path is a symlink")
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
        preexec_fn=_set_parent_death_signal if sys.platform.startswith("linux") else None,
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
