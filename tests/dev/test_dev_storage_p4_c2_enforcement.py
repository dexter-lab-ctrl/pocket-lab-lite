"""Capability and disposable-boundary regressions for C2 enforcement source."""
from pathlib import Path
import os
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts/dev/lite"))

import dev_storage_accounting_enforcement as enforcement
import dev_storage_policy as p


def test_discovery_is_read_only_and_plain_ext4_is_not_quota(tmp_path):
    os.chmod(tmp_path, 0o700)
    before = sorted(tmp_path.iterdir())
    value = enforcement.capability_discovery(tmp_path)
    assert value["schema_version"] == enforcement.DISCOVERY_VERSION
    assert value["filesystem"]["type"] == "ext4"
    assert value["quota"]["supported"] is False
    assert sorted(tmp_path.iterdir()) == before
    plan = enforcement.provisioning_plan(tmp_path)
    assert plan["physical"]["supported"] is False
    assert plan["execution_authorization"] is False


def test_physical_adapter_fails_closed_without_kernel_quota(tmp_path):
    os.chmod(tmp_path, 0o700)
    discovery = enforcement.capability_discovery(tmp_path)
    adapter = enforcement.PhysicalQuotaAdapter({
        "path": str(tmp_path), "mechanism": "project_quota", "kernel_enforced": True,
        "filesystem_identity": discovery["filesystem"]["device_identity"],
        "boundary_identity": "a" * 64, "workspace": "b" * 64,
    })
    assert adapter.supported is False
    with pytest.raises(p.PolicyError, match="PHYSICAL_QUOTA_UNAVAILABLE"):
        adapter.reserve({"aggregate_storage_bytes": 1})


def test_discovery_preserves_readable_cgroup_facts_when_type_file_is_absent(tmp_path, monkeypatch):
    os.chmod(tmp_path, 0o700)
    cgroup = tmp_path / "cgroup"
    cgroup.mkdir(mode=0o700)
    (cgroup / "cgroup.controllers").write_text("memory pids\n", encoding="ascii")
    (cgroup / "cgroup.subtree_control").write_text("memory pids\n", encoding="ascii")
    os.chmod(cgroup / "cgroup.controllers", 0o444)
    os.chmod(cgroup / "cgroup.subtree_control", 0o444)
    os.chmod(cgroup, 0o555)
    monkeypatch.setattr(enforcement, "CGROUP_ROOT", cgroup)
    monkeypatch.setattr(enforcement, "_mount_type", lambda path: ("/", "ext4"))

    value = enforcement.capability_discovery(tmp_path)

    assert value["cgroup_v2"]["mount"] == str(cgroup)
    assert value["cgroup_v2"]["controllers"] == ["memory", "pids"]
    assert value["cgroup_v2"]["delegated_controllers"] == ["memory", "pids"]
    assert value["cgroup_v2"]["type"] is None
    assert value["cgroup_v2"]["service_limits_supported"] is False


def test_marker_owned_workspace_has_explicit_teardown(tmp_path):
    os.chmod(tmp_path, 0o700)
    run_id = "c" * 32
    created = enforcement.provision_workspace(tmp_path, run_id)
    workspace = Path(created["path"])
    assert workspace.is_dir()
    with pytest.raises(p.PolicyError, match="TEARDOWN_NOT_AUTHORIZED"):
        enforcement.teardown_workspace(workspace, run_id)
    result = enforcement.teardown_workspace(workspace, run_id, allow_delete=True)
    assert result["removed"] is True
    assert not workspace.exists()


def test_cgroup_adapter_rejects_untrusted_or_ambient_path(tmp_path):
    with pytest.raises(p.PolicyError, match="SERVICE_BOUNDARY_INVALID"):
        enforcement.CgroupV2Adapter({
            "path": str(tmp_path), "boundary_identity": "a" * 64,
        })
