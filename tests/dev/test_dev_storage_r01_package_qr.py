"""Targeted Package Q-R behavioral regressions.

These fixtures exercise the real local producer and native filesystem
implementations while replacing only the explicitly external boundaries.
They never contact PyPI, create a mount or device node, or use operational
state.
"""
from __future__ import annotations

import io
import os
import socket
from pathlib import Path
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))

import dev_storage_observation as observation
import dev_storage_pypi_generation as pypi
from dev_storage_fs import absolute_dir


def _wheel_bytes(name="example_tool", version="1.0"):
    metadata = (
        "Metadata-Version: 2.1\n"
        f"Name: {name.replace('_', '-')}\n"
        f"Version: {version}\n\n"
    ).encode("ascii")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED) as archive:
        archive.writestr(f"{name}-{version}.dist-info/METADATA", metadata)
        archive.writestr(f"{name}-{version}.dist-info/WHEEL",
                         "Wheel-Version: 1.0\nTag: py3-none-any\n")
    return output.getvalue()


def test_r01_qr_pypi_generation_uses_actual_wheelhouse_and_offline_proof(tmp_path, monkeypatch):
    """Run the real wheelhouse/manifest path with only network and child tools controlled."""
    wheel = _wheel_bytes()
    wheel_name = "example_tool-1.0-py3-none-any.whl"
    calls = []

    def bounded_run(argv, root, deadline, *, offline=False, output=None):
        calls.append((tuple(argv), offline))
        if "download" in argv:
            (root / "wheelhouse").mkdir(mode=0o700, exist_ok=True)
            (root / "wheelhouse" / wheel_name).write_bytes(wheel)
        elif "venv" in argv:
            binary = root / "offline-proof/bin/semgrep"
            binary.parent.mkdir(parents=True, exist_ok=True)
            binary.write_bytes(b"fixture entrypoint")

    def installed_list(_python, _root, _deadline, filename):
        if filename == "bootstrap-distributions.json":
            return [{"name": "pip", "version": "24.0"}]
        return [
            {"name": "pip", "version": "24.0"},
            {"name": "example-tool", "version": "1.0"},
        ]

    monkeypatch.setattr(pypi, "bounded_run", bounded_run)
    monkeypatch.setattr(pypi, "installed_list", installed_list)
    monkeypatch.setattr(pypi, "upstream_digest", lambda row, _deadline: row["sha256"])

    tool = {
        "id": "semgrep",
        "version": "1.0",
        "binary": "semgrep",
        "install": {
            "method": "pypi-venv",
            "package": "example-tool",
            "version": "1.0",
        },
    }
    result = pypi.regenerate(
        tool,
        tmp_path,
        {"producer_id": "developer-tool-cache", "run_id": "a" * 32},
        "amd64",
    )

    assert result[1] == len(wheel)
    assert (tmp_path / pypi.MANIFEST).is_file()
    assert (tmp_path / "requirements.lock").read_text() == (
        "example-tool==1.0 --hash=sha256:" +
        pypi.wheel_rows(tmp_path / "wheelhouse")[0]["sha256"] + "\n"
    )
    assert any("download" in argv and not offline for argv, offline in calls)
    assert any("pip" in argv and offline for argv, offline in calls)


def test_r01_qr_unsafe_native_objects_fail_closed(tmp_path):
    """Dangling/loop links and special objects cannot become valid observations."""
    payload = tmp_path / "payload"
    payload.mkdir(mode=0o700)
    (payload / "regular").write_bytes(b"safe")
    (payload / "dangling").symlink_to(payload / "missing")
    (payload / "loop").symlink_to(payload / "loop")
    try:
        os.mkfifo(payload / "fifo")
    except (AttributeError, OSError) as exc:
        pytest.skip(f"FIFO capability unavailable: {exc}")
    unix_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    socket_path = payload / "socket"
    try:
        previous_cwd = Path.cwd()
        os.chdir(payload)
        try:
            unix_socket.bind("socket")
        finally:
            os.chdir(previous_cwd)
        assert socket_path.is_socket()
        with absolute_dir(tmp_path) as root:
            reader = observation.ProofReader(root)
            for relative in (
                "payload/dangling",
                "payload/loop",
                "payload/fifo",
                "payload/socket",
                "payload/../outside",
            ):
                assert reader.probe(relative) is None
    finally:
        unix_socket.close()


def test_r01_qr_permission_denied_native_probe_fails_closed(tmp_path):
    """A real inaccessible descendant remains unresolved, not zero-sized."""
    private = tmp_path / "private"
    private.mkdir(mode=0o700)
    (private / "payload").write_bytes(b"protected")
    private.chmod(0)
    try:
        with absolute_dir(tmp_path) as root:
            assert observation.ProofReader(root).probe("private/payload") is None
    finally:
        private.chmod(0o700)
