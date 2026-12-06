"""Windows/WSL physical-capacity adapter and fail-closed admission tests."""
import json
import subprocess
from pathlib import Path

import pytest

from p3_storage_fixture import workspace
import dev_storage_capacity as capacity
import dev_storage_policy as policy
from dev_storage_fs import absolute_dir


AT = "2026-12-06T06:00:00Z"
LATER = "2026-12-08T06:00:00Z"


def windows_payload(*, mode="wsl-vhdx", free=128 * 1024**3,
                    distribution="Ubuntu", distribution_id="{fixture}",
                    volume="H", vhdx=123456):
    return {
        "status": "current",
        "schema_version": capacity.WINDOWS_VOLUME_SCHEMA,
        "mode": mode,
        "distribution_name": distribution if mode == "wsl-vhdx" else None,
        "distribution_id": distribution_id if mode == "wsl-vhdx" else None,
        "base_path": "H:\\WSL\\Ubuntu" if mode == "wsl-vhdx" else "H:\\fixtures",
        "vhdx_path": "H:\\WSL\\Ubuntu\\ext4.vhdx" if mode == "wsl-vhdx" else None,
        "vhdx_apparent_bytes": vhdx if mode == "wsl-vhdx" else None,
        "vhdx_physical_bytes": None,
        "volume_token": "\\\\?\\Volume{fixture}",
        "volume_letter": volume,
        "filesystem": "NTFS",
        "free_bytes": free,
        "total_bytes": 512 * 1024**3,
    }


def runner_for(value, *, returncode=0):
    def runner(argv, **kwargs):
        return subprocess.CompletedProcess(argv, returncode,
                                           json.dumps(value), "")
    return runner


def host_observation(*, free=256 * 1024**3, at=AT, mode="wsl-vhdx", volume="H"):
    return {
        "free_bytes": free,
        "observed_at": at,
        "measurement_status": "current",
        "origin": "windows-powershell-registry-volume" if mode == "wsl-vhdx" else "windows-powershell-direct-volume",
        "scope": "Windows physical volume capacity for the operation backing store",
        "confidence": "verified",
        "inode_total": None,
        "inode_free": None,
        "volume_identity": "a" * 64,
        "backing_identity": "b" * 64,
        "distribution_identity": "c" * 64 if mode == "wsl-vhdx" else None,
        "vhdx_apparent_bytes": 123 if mode == "wsl-vhdx" else None,
        "vhdx_physical_bytes": None,
        "volume_letter": volume,
        "filesystem": "NTFS",
        "mode": mode,
    }


def synthetic_filesystem_observation(*, at=AT):
    return {
        "free_bytes": 1024 * 1024**3,
        "observed_at": at,
        "measurement_status": "current",
        "origin": "synthetic-qualification-filesystem",
        "scope": "synthetic qualification filesystem capacity",
        "confidence": "verified",
        "inode_total": 1024 * 1024,
        "inode_free": 1024 * 1024,
    }


def test_valid_wsl_mapping_is_structured_and_sanitized(tmp_path, monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")
    observed = capacity.observe_windows_physical(
        str(tmp_path), distro="Ubuntu", runner=runner_for(windows_payload()), at=AT)
    assert observed["mode"] == "wsl-vhdx"
    assert observed["volume_letter"] == "H"
    assert observed["free_bytes"] == 128 * 1024**3
    assert observed["vhdx_apparent_bytes"] == 123456
    assert observed["vhdx_physical_bytes"] is None
    assert "H:\\WSL" not in json.dumps(observed)
    assert len(observed["volume_identity"]) == 64


def test_non_c_drive_direct_windows_destination_mapping(monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")
    observed = capacity.observe_windows_physical(
        "/mnt/h/isolated-destination", runner=runner_for(
            windows_payload(mode="direct-windows", volume="H")), at=AT)
    assert observed["mode"] == "direct-windows"
    assert observed["volume_letter"] == "H"
    assert observed["vhdx_apparent_bytes"] is None


def test_native_linux_does_not_require_windows_observation(tmp_path, monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "linux")
    config = policy.load_json(policy.CONTRACT / "policy.json")
    req = capacity.requirements(config, "archive", 1024, False)
    with absolute_dir(tmp_path) as source:
        report = capacity.observe(source, source, AT, req, provider="local",
                                   host_observer=lambda *a, **k: pytest.fail("host adapter called"))
    assert report["physical_host"] is None
    assert report["physical_host_status"] == "not_applicable"
    capacity.admit(report, at=AT)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        ({"status": "error", "reason": "P3_WSL_DISTRIBUTION_AMBIGUOUS"}, "P3_WSL_DISTRIBUTION_AMBIGUOUS"),
        ({"status": "error", "reason": "P3_WSL_VHDX_MISSING"}, "P3_WSL_VHDX_MISSING"),
        ({"status": "error", "reason": "P3_WSL_DISTRIBUTION_MISSING"}, "P3_WSL_DISTRIBUTION_MISSING"),
    ],
)
def test_structured_mapping_failures_are_explicit(tmp_path, monkeypatch, error, expected):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")
    with pytest.raises(policy.PolicyError, match=expected):
        capacity.observe_windows_physical(
            str(tmp_path), distro="Ubuntu", runner=runner_for(error), at=AT)


def test_missing_interop_and_timeout_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")

    def missing(*args, **kwargs):
        raise FileNotFoundError("powershell")

    with pytest.raises(policy.PolicyError, match="P3_PHYSICAL_HOST_INTEROP_UNAVAILABLE"):
        capacity.observe_windows_physical(str(tmp_path), distro="Ubuntu", runner=missing, at=AT)

    def timed_out(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    with pytest.raises(policy.PolicyError, match="P3_PHYSICAL_HOST_TIMEOUT"):
        capacity.observe_windows_physical(str(tmp_path), distro="Ubuntu", runner=timed_out, at=AT)


def test_malformed_and_incorrect_volume_output_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")
    malformed = lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, "{", "")
    with pytest.raises(policy.PolicyError, match="P3_PHYSICAL_HOST_OUTPUT_INVALID"):
        capacity.observe_windows_physical(str(tmp_path), distro="Ubuntu", runner=malformed, at=AT)

    wrong = windows_payload(distribution="Other")
    with pytest.raises(policy.PolicyError, match="P3_PHYSICAL_HOST_OUTPUT_INVALID"):
        capacity.observe_windows_physical(
            str(tmp_path), distro="Ubuntu", runner=runner_for(wrong), at=AT)

    with pytest.raises(policy.PolicyError, match="P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED"):
        capacity.observe_windows_physical("/mnt/pocketlab-nas", runner=runner_for(windows_payload()), at=AT)


def test_direct_destination_and_wsl_source_are_checked_without_double_counting(tmp_path, monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")
    monkeypatch.setattr(capacity, "observation", lambda fd, at, scope: synthetic_filesystem_observation(at=at))
    config = policy.load_json(policy.CONTRACT / "policy.json")
    req = capacity.requirements(config, "archive", 1024, False)

    def host(path, *, at):
        return host_observation(mode="direct-windows" if str(path).startswith("/mnt/h/") else "wsl-vhdx",
                                volume="H" if str(path).startswith("/mnt/h/") else "H", at=at)

    source_path = str(tmp_path)
    destination_path = tmp_path / "direct-destination"
    destination_path.mkdir()
    with absolute_dir(tmp_path) as source, absolute_dir(destination_path) as destination:
        report = capacity.observe(source, destination, AT, req, provider="local",
                                  source_path=source_path, destination_path="/mnt/h/isolated",
                                  host_observer=host)
    assert report["physical_host_status"] == "current"
    assert len(report["physical_host"]["observations"]) == 2
    assert report["physical_host"]["free_bytes"] == 256 * 1024**3
    capacity.admit(report, at=AT)


def test_stale_and_insufficient_physical_observation_are_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")
    config = policy.load_json(policy.CONTRACT / "policy.json")
    req = capacity.requirements(config, "archive", 1024, False)
    with absolute_dir(tmp_path) as source:
        stale = capacity.observe(source, source, AT, req, provider="local",
                                 host_observer=lambda path, *, at: host_observation(at=AT))
        with pytest.raises(policy.PolicyError, match="P3_CAPACITY_STALE"):
            capacity.admit(stale, at=LATER)
        low = capacity.observe(source, source, AT, req, provider="local",
                               host_observer=lambda path, *, at: host_observation(free=1, at=at))
        with pytest.raises(policy.PolicyError, match="P3_CAPACITY_INSUFFICIENT"):
            capacity.admit(low, at=AT)


def test_unknown_or_changed_capacity_blocks_before_effect(tmp_path, monkeypatch):
    monkeypatch.setattr(capacity, "platform_kind", lambda: "wsl2")
    config = policy.load_json(policy.CONTRACT / "policy.json")
    req = capacity.requirements(config, "archive", 1024, False)
    with absolute_dir(tmp_path) as source:
        unknown = capacity.observe(source, source, AT, req, provider="local",
                                   host_observer=lambda *a, **k: (_ for _ in ()).throw(
                                       policy.PolicyError("P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED")))
        assert unknown["physical_host"] is None
        with pytest.raises(policy.PolicyError, match="P3_PHYSICAL_HOST_MAPPING_UNSUPPORTED"):
            capacity.admit(unknown, at=AT)
        current = {"free": 256 * 1024**3}
        def changing(path, *, at):
            return host_observation(free=current["free"], at=at)
        before = capacity.observe(source, source, AT, req, provider="local", host_observer=changing)
        current["free"] = 1
        after = capacity.observe(source, source, AT, req, provider="local", host_observer=changing)
        assert before["physical_host"]["free_bytes"] > after["physical_host"]["free_bytes"]
        with pytest.raises(policy.PolicyError, match="P3_CAPACITY_INSUFFICIENT"):
            capacity.admit(after, at=AT)


def test_forged_plan_capacity_cannot_be_admitted(workspace):
    plan = workspace.manager.plan(workspace.run, "archive")
    forged = json.loads(json.dumps(plan))
    forged["details"]["capacity"]["peak_bytes"] = 0
    with pytest.raises(policy.PolicyError, match="P3_PLAN_DIGEST_MISMATCH"):
        workspace.manager.preview(forged, digest=plan["plan_id"])
