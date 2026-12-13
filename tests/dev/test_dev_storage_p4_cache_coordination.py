"""Source-authored cache consumer contention and scope regressions."""
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_cache_coordination as coordination
import documentation_security_tools as tools


def test_actual_cross_process_cache_lock(tmp_path):
    root = tmp_path / "cache"
    argv = [sys.executable, "-c",
            "import sys; from pathlib import Path; "
            "sys.path.insert(0, sys.argv[1]); "
            "from dev_storage_cache_coordination import cache_scope; "
            "with_source = cache_scope(Path(sys.argv[2]), timeout=0.1); "
            "with_source.__enter__(); with_source.__exit__(None,None,None)",
            str(ROOT / "scripts/dev/lite"), str(root)]
    with coordination.cache_scope(root):
        blocked = subprocess.run(argv, capture_output=True, timeout=5, check=False)
        assert blocked.returncode != 0
        assert b"P4_CACHE_BUSY" in blocked.stderr
    assert subprocess.run(argv, capture_output=True, timeout=5, check=False).returncode == 0


def test_installer_cannot_adopt_managed_generation(tmp_path, monkeypatch):
    managed = tmp_path / "generations"
    monkeypatch.setattr(coordination, "MANAGED_GENERATIONS", managed)
    for target in (managed, managed / "run", tmp_path):
        with pytest.raises(ValueError, match="P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN"):
            coordination.reject_managed_installer_root(target)
    coordination.reject_managed_installer_root(tmp_path / "normal-cache")


def test_offline_wheelhouse_rejects_extra_members(tmp_path):
    wheel = tmp_path / "a.whl"
    wheel.write_bytes(b"fixture")
    expected = [{"name": wheel.name, "sha256": tools.sha256(wheel)}]
    assert tools._verify_wheelhouse(tmp_path, expected)
    (tmp_path / "extra.whl").write_bytes(b"unexpected")
    assert not tools._verify_wheelhouse(tmp_path, expected)


def test_managed_flag_is_not_producer_authority(tmp_path):
    with pytest.raises(ValueError, match="P4_MANAGED_CACHE_PRODUCER_REQUIRED"):
        tools.github_release({}, tmp_path, "amd64", True, managed=True)


def test_managed_process_scope_holds_generation_identity_through_child_boundary(tmp_path, monkeypatch):
    from dev_storage_fs import absolute_dir, relative_dir
    import dev_storage_policy as p

    root = tmp_path / "repo"
    root.mkdir(mode=0o700)
    monkeypatch.setattr(p, "ROOT", root)
    run = "a" * 32
    tool = {"id": "fixture", "version": "1", "install": {"method": "github-release"}}
    relative = ".pocketlab-dev/tools/p4-cache-generations"
    with absolute_dir(root) as repo, relative_dir(repo, relative, create=True, private=True) as namespace:
        with relative_dir(namespace, run, create=True, private=True) as generation:
            with coordination.managed_generation(root, namespace, generation, run, tool, "amd64"):
                with coordination.managed_process_scope():
                    assert coordination.require_managed_generation(
                        root / relative / run, tool, "amd64") == generation


def test_managed_github_readback_rejects_extra_members(tmp_path):
    import hashlib
    import json
    from dev_storage_fs import absolute_dir
    from dev_storage_cache_generation import github_payload
    from dev_storage_policy import PolicyError
    tool = {"id": "fixture", "version": "1", "install": {
        "asset_regex": {"amd64": "asset"}, "tag": "v1"}}
    parent = tmp_path / "fixture/1/amd64"
    parent.mkdir(parents=True)
    data = b"isolated fixture"
    (parent / "asset").write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    (parent / "verified.json").write_text(json.dumps({
        "asset_name": "asset", "sha256": digest, "release_tag": "v1"}))
    with absolute_dir(tmp_path) as fd:
        assert github_payload(fd, tool, "amd64") == ("asset", digest, len(data))
        (parent / "other").write_bytes(b"unexpected")
        with pytest.raises(PolicyError, match="P4_CACHE_MEMBERSHIP_CHANGED"):
            github_payload(fd, tool, "amd64")


def test_replacement_requires_distinct_later_compatible_exact_payload():
    from dev_storage_cache_payload import compare
    import dev_storage_policy as p
    first = {"run_id": "a" * 32, "root_identity": "1", "payload_identity": "2", "workspace": "w",
             "compatibility_digest": "c", "members": [{"name": "payload"}], "member_digest": "m"}
    second = {**first, "run_id": "b" * 32, "root_identity": "3", "payload_identity": "4"}
    old = ({}, {"completed_at": "2026-12-01T00:00:00Z"}, first, {})
    new = ({}, {"completed_at": "2026-12-02T00:00:00Z"}, second, {})
    assert compare(old, new)["execution_authorization"] is False
    for field, value in (("payload_identity", "2"), ("workspace", "other"),
                         ("compatibility_digest", "other"), ("members", [])):
        with pytest.raises(p.PolicyError, match="P4_CACHE_REPLACEMENT_UNSUITABLE"):
            compare(old, (new[0], new[1], {**second, field: value}, new[3]))


def test_registered_cache_scope_is_exact_and_never_legacy(tmp_path):
    from dev_storage_authority import registered_authority
    import dev_storage_activation as activation
    import dev_storage_profiles as profiles
    import dev_storage_policy as p
    with pytest.raises(p.PolicyError):
        registered_authority(tmp_path, "developer-tool-cache")
    authority = registered_authority(tmp_path, "developer-tool-cache", artifact_class=profiles.CACHE_CLASS)
    assert authority.capabilities == {"archive", "quarantine", "retire", "restore", "recover"}
    assert activation.scopes_for(profiles.CACHE_CLASS) == {"archive", "quarantine", "retire", "restore"}
    with pytest.raises(p.PolicyError):
        activation.scope_label("browser-tests", "retire")


def test_cache_profile_cannot_adopt_arbitrary_tree():
    import dev_storage_profiles as profiles
    import dev_storage_policy as p
    rows = [{"name": "payload", "type": "directory", "size": 0, "sha256": None},
            {"name": "payload/asset", "type": "file", "size": 1, "sha256": "a" * 64}]
    assert profiles.select("developer-tool-cache", rows, profiles.CACHE) == profiles.binding(profiles.CACHE)
    with pytest.raises(p.PolicyError):
        profiles.select("developer-tool-cache", [rows[0], {**rows[1], "name": "payload/other/asset"}], profiles.CACHE)
    with pytest.raises(p.PolicyError):
        profiles.select("developer-tool-cache", rows, profiles.TREE)


def test_cache_namespace_rejects_unregistered_top_level(tmp_path):
    from dev_storage_cache_authority import namespace_entries
    from dev_storage_fs import absolute_dir
    import dev_storage_policy as p
    (tmp_path / "wheelhouse").mkdir()
    (tmp_path / "offline-proof").mkdir()
    original = {"tool_id": "semgrep", "method": "pypi-venv"}
    with absolute_dir(tmp_path) as fd:
        assert namespace_entries(fd, original) == []
        (tmp_path / "unreviewed-consumer.json").write_text("{}")
        with pytest.raises(p.PolicyError, match="P4_CACHE_REFERENCE_SCOPE_UNCERTAIN"):
            namespace_entries(fd, original)


def test_shared_descriptor_leases_coordinate_existing_writer(tmp_path):
    from dev_storage_fs import absolute_dir, descriptor_lease
    from dev_storage_receipts import lock
    from dev_storage_policy import PolicyError
    with absolute_dir(tmp_path) as fd:
        with lock(fd, shared=True), descriptor_lease(fd, shared=True):
            with pytest.raises(PolicyError, match="P3_LOCK_BUSY"):
                with lock(fd, timeout=0):
                    pytest.fail("conflicting writer entered")
        with lock(fd):
            with pytest.raises(PolicyError, match="P3_LOCK_BUSY"):
                with descriptor_lease(fd, shared=True, timeout=0):
                    pytest.fail("conflicting reader entered")


def test_shared_lease_blocks_cross_process_cache_writer(tmp_path):
    from dev_storage_fs import absolute_dir
    from dev_storage_receipts import lock
    root = tmp_path / "cache"
    root.mkdir(mode=0o700)
    argv = [sys.executable, "-c",
            "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
            "from dev_storage_cache_coordination import cache_scope; "
            "lease=cache_scope(Path(sys.argv[2]), timeout=0.1); "
            "lease.__enter__(); lease.__exit__(None,None,None)",
            str(ROOT / "scripts/dev/lite"), str(root)]
    with absolute_dir(root) as fd, lock(fd, shared=True):
        result = subprocess.run(argv, capture_output=True, timeout=5, check=False)
        assert result.returncode != 0 and b"P4_CACHE_BUSY" in result.stderr
    assert subprocess.run(argv, capture_output=True, timeout=5, check=False).returncode == 0


def test_ordered_leases_reject_alias_and_release_on_cancellation(tmp_path):
    from dev_storage_fs import absolute_dir, ordered_artifact_leases, descriptor_lease
    from dev_storage_policy import PolicyError
    left, right = tmp_path / "left", tmp_path / "right"
    left.mkdir()
    right.mkdir()
    with absolute_dir(left) as a, absolute_dir(right) as b:
        with pytest.raises(PolicyError, match="P4_LEASE_ALIAS"):
            with ordered_artifact_leases((a, a)):
                pytest.fail("alias entered")
        calls = iter((False, False, True))
        with pytest.raises(PolicyError, match="P4_LEASE_CANCELLED"):
            with ordered_artifact_leases((b, a), cancelled=lambda: next(calls)):
                pytest.fail("cancelled scope entered")
        with descriptor_lease(a, timeout=0), descriptor_lease(b, timeout=0):
            pass
        with ordered_artifact_leases((b, a)), pytest.raises(PolicyError, match="P3_LOCK_BUSY"):
            with descriptor_lease(a, timeout=0):
                pytest.fail("conflicting writer entered")


def test_cache_reference_view_never_infers_external_closure():
    import dev_storage_policy as p
    from dev_storage_profiles import CACHE, CACHE_CLASS
    from dev_storage_references import shared_view
    owner = {"producer_id": "developer-tool-cache", "profile": CACHE,
             "run_id": "a" * 32, "workspace": "b" * 64, "root_identity": "c" * 64}
    view = shared_view(owner, CACHE_CLASS, profile_reference_digest="d" * 64,
                       holds={}, replacement_digest="e" * 64)
    assert view["body"]["disposition"] == "incomplete"
    assert view["body"]["external_reader_closure"] == "unproven"
    assert view["body"]["source_mutation_admitted"] is False
    assert view["digest"] == p.digest(view["body"])


def test_process_exit_releases_kernel_lease(tmp_path):
    from dev_storage_fs import absolute_dir, descriptor_lease
    from dev_storage_policy import PolicyError
    argv = [sys.executable, "-c",
            "import sys, os; sys.path.insert(0, sys.argv[1]); "
            "from dev_storage_fs import absolute_dir, descriptor_lease; "
            "fd=absolute_dir(sys.argv[2]); d=fd.__enter__(); "
            "lease=descriptor_lease(d); lease.__enter__(); os._exit(0)",
            str(ROOT / "scripts/dev/lite"), str(tmp_path)]
    assert subprocess.run(argv, timeout=5, check=False).returncode == 0
    with absolute_dir(tmp_path) as fd, descriptor_lease(fd, timeout=0):
        pass


def test_cross_namespace_read_transaction_blocks_writers_and_rejects_aliases(tmp_path):
    from dev_storage_fs import absolute_dir, relative_dir, descriptor_lease
    from dev_storage_references import consumer_read_leases
    from dev_storage_policy import PolicyError
    run = "a" * 32
    for base in ("namespace-a", "namespace-b"):
        (tmp_path / base / run).mkdir(parents=True, mode=0o700)
        (tmp_path / base).chmod(0o700)
    with absolute_dir(tmp_path) as repo:
        with consumer_read_leases(repo, [("namespace-b", run), ("namespace-a", run)]) as held:
            assert len(held) == 2
            for base in ("namespace-a", "namespace-b"):
                with relative_dir(repo, base) as namespace:
                    with pytest.raises(PolicyError, match="P3_LOCK_BUSY"):
                        with descriptor_lease(namespace, timeout=0):
                            pass
                    with relative_dir(namespace, run) as artifact:
                        with pytest.raises(PolicyError, match="P3_LOCK_BUSY"):
                            with descriptor_lease(artifact, timeout=0):
                                pass
        with pytest.raises(PolicyError, match="P4_LEASE_ALIAS"):
            with consumer_read_leases(repo, [("namespace-a", run), ("namespace-a", run)]):
                pass

def test_read_transaction_rejects_nested_namespaces(tmp_path):
    from dev_storage_fs import absolute_dir
    from dev_storage_references import consumer_read_leases
    import dev_storage_policy as p
    run = "a" * 32
    outer = tmp_path / "namespace"
    inner = outer / "nested"
    for path in (outer, inner, outer / run, inner / run):
        path.mkdir(mode=0o700)
    with absolute_dir(tmp_path) as repo:
        with pytest.raises(p.PolicyError, match="P4_LEASE_NAMESPACE_OVERLAP"):
            with consumer_read_leases(repo, [("namespace", run), ("namespace/nested", run)]):
                pytest.fail("overlapping namespace admitted")


def test_installer_rechecks_generation_boundary_under_writer_lease(tmp_path, monkeypatch):
    from contextlib import contextmanager
    events = []
    @contextmanager
    def lease(root):
        events.append("leased")
        yield
    def guard(root):
        events.append(str(root))
        if events.count(str(root)) == 2 and events.index("leased") < len(events) - 1:
            raise ValueError("P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN")
    monkeypatch.setattr(coordination, "cache_scope", lease)
    monkeypatch.setattr(coordination, "reject_managed_installer_root", guard)
    @coordination.coordinated_install
    def install(*args):
        pytest.fail("installer called after managed boundary changed")
    with pytest.raises(ValueError, match="P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN"):
        install({"id": "tool", "binary": "tool"}, tmp_path / "install", tmp_path / "cache", "arch", False)


def test_actual_tool_check_cannot_execute_managed_generation_or_symlink(tmp_path, monkeypatch):
    managed = tmp_path / "managed"
    managed.mkdir()
    generation = managed / ("a" * 32)
    generation.mkdir()
    binary = generation / "tool"
    binary.write_text("fixture")
    binary.chmod(0o700)
    install = tmp_path / "install"
    (install / "bin").mkdir(parents=True)
    link = install / "bin" / "tool"
    link.symlink_to(binary)
    monkeypatch.setattr(coordination, "MANAGED_GENERATIONS", managed)
    monkeypatch.setattr(tools, "run_capture", lambda *args, **kwargs: pytest.fail("protected executable invoked"))
    tool = {"id": "tool", "binary": "tool", "version": "1", "validation_command": ["tool", "--version"],
            "smoke_command": ["tool", "--help"]}
    for candidate in (binary, link):
        with pytest.raises(ValueError, match="P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN"):
            tools.version_matches(tool, candidate)
        with pytest.raises(ValueError, match="P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN"):
            tools.smoke_test(tool, candidate)
    with pytest.raises(ValueError, match="P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN"):
        tools.local_binary(tool, install)
    link.unlink()
    monkeypatch.setattr(tools.shutil, "which", lambda name: str(binary))
    with pytest.raises(ValueError, match="P4_MANAGED_CACHE_INSTALLER_SCOPE_FORBIDDEN"):
        tools.locate_binary(tool, install)

def test_stage2a_replacement_requires_exact_durable_lineage(tmp_path, monkeypatch):
    import dev_storage_cache_authority as authority
    import dev_storage_dependency_authority as dependencies
    import dev_storage_policy as p
    original, replacement = {"run": "original"}, {"run": "replacement"}
    comparison = {"old_run_id": "a" * 32, "replacement_run_id": "b" * 32}
    monkeypatch.setattr(dependencies, "endpoint_for_owner", lambda owner: owner)
    rows = []
    monkeypatch.setattr(dependencies, "direct_dependencies", lambda *args: rows)
    with pytest.raises(p.PolicyError, match="P4_CACHE_REPLACEMENT_DEPENDENCY_INCOMPLETE"):
        authority.require_replacement_dependency(tmp_path, original, replacement, comparison)
    rows.append({"source": original, "relation_type": "replacement_lineage",
                 "state": "retained", "lineage": {"plan_id": "c" * 64}})
    with pytest.raises(p.PolicyError, match="P4_CACHE_REPLACEMENT_DEPENDENCY_INCOMPLETE"):
        authority.require_replacement_dependency(tmp_path, original, replacement, comparison)
    rows[0]["lineage"]["plan_id"] = p.digest(comparison)
    assert authority.require_replacement_dependency(tmp_path, original, replacement, comparison) == rows[0]
    rows.append(dict(rows[0]))
    with pytest.raises(p.PolicyError, match="P4_CACHE_REPLACEMENT_DEPENDENCY_INCOMPLETE"):
        authority.require_replacement_dependency(tmp_path, original, replacement, comparison)
