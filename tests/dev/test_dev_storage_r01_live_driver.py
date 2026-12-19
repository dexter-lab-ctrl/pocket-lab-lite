"""Source-only authored regressions for bounded QL-I stage coordination."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
spec = importlib.util.spec_from_file_location(
    "r01_live_driver", ROOT / "scripts/dev/lite/run-r01-live-qualification.py")
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)


def test_stage_reconciles_observation_without_reexecution(tmp_path):
    tmp_path.chmod(0o700)
    run = {"run_id": "a" * 32, "binding": {"policy_digest": "b" * 64}}
    calls = []
    def execute(path):
        calls.append(path.name)
        return {"status": "collected_unsigned"}
    with q.absolute_dir(tmp_path) as fd:
        first = q.run_stage(fd, tmp_path, run, "github", execute, execute)
        second = q.run_stage(fd, tmp_path, run, "github",
            lambda _: pytest.fail("must not replay"), lambda _: {"status": "collected_unsigned"})
        assert first == second and calls == ["github"]


def test_interrupted_effect_never_replayed(tmp_path):
    tmp_path.chmod(0o700)
    run = {"run_id": "a" * 32, "binding": {"policy_digest": "b" * 64}}
    def interrupted(_):
        raise RuntimeError("fixture interruption")
    with q.absolute_dir(tmp_path) as fd:
        with pytest.raises(RuntimeError):
            q.run_stage(fd, tmp_path, run, "github", interrupted, interrupted)
        with pytest.raises(q.Blocked, match="QLI_STAGE_EFFECT_UNCERTAIN"):
            q.run_stage(fd, tmp_path, run, "github",
                        lambda _: pytest.fail("unsafe replay"), interrupted)


def test_changed_terminal_readback_blocks_resume(tmp_path):
    tmp_path.chmod(0o700)
    run = {"run_id": "a" * 32, "binding": {"policy_digest": "b" * 64}}
    with q.absolute_dir(tmp_path) as fd:
        q.run_stage(fd, tmp_path, run, "github",
                    lambda _: {"digest": "one"}, lambda _: {})
        with pytest.raises(q.Blocked, match="QLI_STAGE_READBACK_CHANGED"):
            q.run_stage(fd, tmp_path, run, "github",
                lambda _: pytest.fail("unsafe replay"), lambda _: {"digest": "two"})


def test_anchor_reads_only_and_pins_current(monkeypatch):
    checkpoint = {"sequence": 4}
    policy = {"checkout": "/home/fixture/pocketlab-p4-qualification-fixture",
        "anchor": {"socket": "/run/fixture/anchor.sock", "public_key": "a" * 64,
                   "service_uid": 1001, "workspace": "b" * 64,
                   "checkpoint_digest": q.p.digest(checkpoint), "sequence": 4}}
    requests = []
    class FakeClient:
        def __init__(self, key, exchange):
            assert key == policy["anchor"]["public_key"]
        def request(self, workspace, action):
            requests.append((workspace, action))
            return {"current": checkpoint, "pending": None}
    monkeypatch.setattr(q, "Client", FakeClient)
    result = q.anchor_read(policy)
    assert requests == [("b" * 64, "read")]
    assert result["transition_qualification"] is False
    policy["anchor"]["sequence"] = 5
    with pytest.raises(q.Blocked, match="QLI_EXTERNAL_CHECKPOINT_CHANGED_OR_PENDING"):
        q.anchor_read(policy)


def test_environment_does_not_forward_credentials(monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_TOKEN", "fixture")
    monkeypatch.setenv("POCKETLAB_NATS_URL", "fixture")
    monkeypatch.setenv("HTTPS_PROXY", "fixture")
    policy = {"cgroup_parent": "/sys/fs/cgroup/fixture", "cgroup_identity": "a" * 64}
    env = q._env(policy, tmp_path)
    assert all(name not in env for name in ("GITHUB_TOKEN", "POCKETLAB_NATS_URL", "HTTPS_PROXY"))
