"""Disposable doubles only. Keep all possible operations inside this test module."""
from dataclasses import dataclass, replace
import importlib.util
import json
import os
from pathlib import Path
import sys
import time
from threading import Lock
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance as cli
import assurance_experiments as catalog
from assurance_invariants import INVARIANTS, example
from assurance_plan import schema
from assurance_source import canonical, digest
from assurance_trace import observe, require
from qualification_webdav import PREFIX, build_app


@dataclass(frozen=True)
class Fixture:
    run: str
    candidate: str
    owner: str
    target: str = "fixture"
    authorized: bool = True
    capacity: bool = True
    private: bool = True
    steady: bool = True
    visible: bool = True


class Trial:
    """One local example, no path, PID, process, command or callback supplied by a caller."""
    def __init__(self, name, scope, slot=None):
        self.slot = slot if slot is not None else Lock()
        require(name in catalog.EXPERIMENTS and scope.target == "fixture" and scope.owner == "resilience")
        require(scope.commit and scope.tree)
        self.name = name
        self.scope = scope
        self.expected = Fixture(scope.run, scope.commit, scope.receipt)
        self.deadline = time.monotonic() + 10
        self.outcome = {"workload": "NOT_ASSESSED", "fault": "NOT_ASSESSED", "recovery": "NOT_ASSESSED",
                        "cleanup": "NOT_ASSESSED", "claim": "RETAINED", "stop": None}
        self.started = False

    def guard(self, state):
        require(type(state) is Fixture and state == self.expected and all(
            v is True for v in (state.authorized, state.capacity, state.private, state.steady, state.visible))
            and time.monotonic() <= self.deadline)

    def start(self, state):
        self.guard(state)
        require(not self.started and self.slot.acquire(blocking=False))
        self.started = True
        observe(self.scope, "runner", "OBSERVED", reason="CHECKPOINT")

    def arm(self, state):
        self.guard(state)
        require(self.started and self.outcome["fault"] == "NOT_ASSESSED")
        self.outcome["fault"] = "STARTED"

    def finish(self, state, *, expected, recovered, cleaned):
        require(self.started and self.outcome["fault"] == "STARTED")
        self.outcome.update(fault="OBSERVED", workload="PASS" if expected is True else "FAIL",
                            recovery="PASS" if recovered is True else "PARTIAL")
        try:
            self.guard(state)
            require(cleaned is True)
        except ValueError:
            self.outcome.update(stop="RETAIN_INCOMPLETE", cleanup="BLOCKED")
        else:
            self.slot.release()
            self.outcome.update(cleanup="PASS", claim="SETTLED",
                                stop=None if expected and recovered else "UNEXPECTED_RESULT")
        for stage in ("recovery", "cleanup"):
            observe(self.scope, stage, self.outcome[stage])
        return self.outcome


@pytest.fixture
def owner(monkeypatch):
    spec = importlib.util.spec_from_file_location("assurance_fixture_owner",
        ROOT / "scripts/dev/lite/run-isolated-runtime-qualification.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    # Keep read-only path containment on the real os.path module while
    # doubling the process-group primitive. No host process may be touched.
    monkeypatch.setattr(module.os, "killpg", Mock())
    monkeypatch.setattr(module, "subprocess", SimpleNamespace(Popen=Mock(side_effect=AssertionError),
                                                           TimeoutExpired=TimeoutError))
    monkeypatch.setattr(module, "_proc_start_ticks", lambda pid: 42)
    monkeypatch.setattr(module, "_proc_has_marker", lambda pid, marker: False)
    return module


def test_catalog_is_closed_and_read_only(capsys):
    assert cli.main(["experiments", "--format", "json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert len(report["experiments"]) == len(catalog.EXPERIMENTS)
    for item in report["experiments"]:
        assert item["invariant"] in INVARIANTS and (ROOT / item["test"]).is_file()
        assert not item["dispatch"] and item == catalog.describe(item["id"])
    for key in ("pid", "path", "timing", "command", "url", "sql", "env", "host"):
        invalid = {**report, "experiments": [dict(report["experiments"][0], **{key: "unregistered"})]}
        with pytest.raises(ValueError):
            schema(ROOT, "experiments", invalid)
    assert cli.main(["experiments:describe", "--experiment", "../other", "--format", "json"]) == 2
    with pytest.raises(SystemExit):
        cli.options(["experiments", "--pid", "1"])


@pytest.mark.parametrize("field,bad", [("owner", "foreign"), ("run", "other"), ("candidate", "other"),
    ("private", False), ("target", "production"), ("target", "physical"), ("authorized", False),
    ("capacity", None), ("visible", False), ("steady", False)])
def test_stop_before_effect_and_retain_on_lost_proof(field, bad, record_property):
    with example("INV-07", 682, (1,), record_property, owner="resilience") as (scope, actions):
        for _ in actions:
            trial = Trial("worker-restart", scope)
            changed = replace(trial.expected, **{field: bad})
            with pytest.raises(ValueError):
                trial.start(changed)
            trial.start(trial.expected)
            contender = Trial("worker-restart", scope, trial.slot)
            with pytest.raises(ValueError):
                contender.start(contender.expected)
            with pytest.raises(ValueError):
                trial.start(trial.expected)
            with pytest.raises(ValueError):
                trial.arm(changed)
            trial.arm(trial.expected)
            with pytest.raises(ValueError):
                trial.arm(trial.expected)
            result = trial.finish(changed, expected=False, recovered=True, cleaned=True)
            assert result["claim"] == "RETAINED" and result["cleanup"] == "BLOCKED"
            assert result["workload"] == "FAIL" and result["recovery"] == "PASS"


@pytest.mark.parametrize("attribute", ("api", "worker"))
def test_restart_only_exact_process(owner, attribute, record_property, tmp_path, monkeypatch):
    with example("INV-07", 683, (1,), record_property, owner="resilience") as (scope, actions):
        for _ in actions:
            trial = Trial(attribute + "-restart", scope)
            trial.start(trial.expected)
            run = object.__new__(owner.QualificationRun)
            run.run_id, run.processes = scope.run, []
            process = Mock(pid=7)
            process.poll.return_value = None
            handle = owner.OwnedProcess(process, run_id=scope.run, log=tmp_path / "log",
                                        argv=[], env={}, cwd=tmp_path)
            setattr(run, attribute, handle)
            with pytest.raises(owner.QualificationError):
                run._restart_owned_service(attribute)
            monkeypatch.setattr(owner, "_proc_has_marker", lambda pid, m: m.endswith("=" + scope.run))
            handle.start_ticks = 41
            with pytest.raises(owner.QualificationError):
                run._restart_owned_service(attribute)
            owner.os.killpg.assert_not_called()
            handle.start_ticks = 42
            replacement = SimpleNamespace(pid=8)
            launch = Mock(return_value=replacement)
            monkeypatch.setattr(owner.OwnedProcess, "launch", launch)
            trial.arm(trial.expected)
            assert run._restart_owned_service(attribute) == (7, 8)
            owner.os.killpg.assert_called_once_with(7, owner.signal.SIGKILL)
            assert run.processes == [replacement] and launch.call_count == 1
            observe(scope, attribute, "OBSERVED")
            assert trial.finish(trial.expected, expected=True, recovered=True, cleaned=True)["claim"] == "SETTLED"


def test_broker_stop_uncertain_never_restarts(owner):
    broker = object.__new__(owner.DisposableNats)
    broker.process = Mock()
    broker.process.stop.return_value = False
    broker.start = Mock()
    with pytest.raises(owner.QualificationError):
        broker.restart()
    broker.start.assert_not_called()
    broker.process.stop.return_value = True
    broker.restart()
    broker.start.assert_called_once_with()


def test_foreign_agent_marker_then_registered_replacement(owner, tmp_path, monkeypatch):
    run = object.__new__(owner.QualificationRun)
    run.node_id, run.run_id = "fixture", "a" * 24
    run.paths = SimpleNamespace(root=tmp_path)
    path = tmp_path / "pm2/qualification-processes.json"
    path.parent.mkdir(mode=0o700)
    def record(pid):
        path.write_text(json.dumps([dict(name="pocketlab-agent-fixture", pid=pid)]))
    record(7)
    with pytest.raises(owner.QualificationError):
        run._kill_owned_agent()
    owner.os.killpg.assert_not_called()
    monkeypatch.setattr(owner, "_proc_has_marker", lambda pid, m: m.endswith("=" + run.run_id))
    assert run._kill_owned_agent() == (7, 42)
    owner.os.killpg.assert_called_once_with(7, owner.signal.SIGKILL)
    record(8)
    run._wait_agent = Mock()
    assert run._wait_agent_recovery(7) and run.agent_pid == 8


def test_fixed_webdav_fault_and_recovery(tmp_path, record_property):
    with example("INV-02", 1701, (1,), record_property, owner="resilience") as (scope, actions):
        for _ in actions:
            trial = Trial("webdav-503", scope)
            folder = tmp_path / "objects"
            user, password, control = ("fixture", uuid4().hex, uuid4().hex)
            resource = "/" + PREFIX + "/sample.bin"
            with TestClient(build_app(folder, user, password, control)) as client:
                assert client.put(resource, content=b"sample").status_code == 401
                assert not (folder / "sample.bin").exists()
                trial.start(trial.expected)
                trial.arm(trial.expected)
                response = client.post("/__qualification__/fault", headers={"x-qualification-control": control},
                                       json=dict(operation="PUT", status=503, remaining=1))
                assert response.status_code == 200
                assert client.put(resource, content=b"sample", auth=(user, password)).status_code == 503
                assert not (folder / "sample.bin").exists()
                observe(scope, "api", "FAIL", reason="RETRY")
                assert client.put(resource, content=b"sample", auth=(user, password)).status_code == 201
                assert (folder / "sample.bin").read_bytes() == b"sample"
            assert trial.finish(trial.expected, expected=True, recovered=True, cleaned=True)["cleanup"] == "PASS"


def test_interruption_and_deadline(record_property):
    with example("INV-07", 683, (1,), record_property, owner="resilience") as (scope, actions):
        for _ in actions:
            trial = Trial("worker-restart", scope)
            trial.start(trial.expected)
            trial.deadline = 0
            with pytest.raises(ValueError):
                trial.arm(trial.expected)
            assert trial.outcome["fault"] == "NOT_ASSESSED" and trial.outcome["claim"] == "RETAINED"
            interrupted = Trial("worker-restart", scope)
            interrupted.start(interrupted.expected)
            with pytest.raises(KeyboardInterrupt):
                interrupted.arm(interrupted.expected)
                raise KeyboardInterrupt
            assert interrupted.outcome["claim"] == "RETAINED"
            assert interrupted.outcome["cleanup"] == "NOT_ASSESSED"


def test_owner_receipt_keeps_failure_and_partial_cleanup(monkeypatch):
    run = "e" * 24
    candidate = "d" * 40
    doc = dict(schema_version=1, run_id=run, qualification_mode="DEV-PC CANDIDATE",
               candidate_sha=candidate, sanitized=True, status="FAIL",
               isolation_preflight={k: True for k in ("filesystem_root_bound", "destination_not_production",
                   "production_credentials_removed", "production_nats_not_used", "production_pm2_not_used",
                   "synthetic_media_only")},
               cleanup={"owned_processes_stopped": True},
               scenarios=dict(exact_candidate_runtime=dict(status="PASS", api=candidate, worker=candidate,
                                                           node_agent=candidate, supervisor=candidate),
                              owned_worker_crash_recovery=dict(status="PASS", old_pid_owned=True,
                                                               new_pid_observed=True)))
    monkeypatch.setattr(catalog, "read_owned", lambda *a: canonical(doc))
    monkeypatch.setattr("assurance_source.resolve", lambda *a: (candidate, "f"*40))
    result = catalog.receipt(ROOT, "worker-restart", run, "HEAD")
    assert result["workload"] == "FAIL" and result["stop"] == "RETAIN_INCOMPLETE"
    assert result["recovery"] == "OBSERVED" and result["cleanup"] == "PARTIAL"
    assert result["scenario"]["trace"] == result["trace"]["identity"]
    assert result["trace"]["scope"]["receipt"] == digest(doc)
    doc["run_id"] = "a"*24
    with pytest.raises(ValueError):
        catalog.receipt(ROOT, "worker-restart", run, "HEAD")


def test_advanced_isolated_readback_uses_original_owner_and_distinct_cleanup(owner, tmp_path):
    from assurance_remote_evidence import isolated_recovery

    state = tmp_path / "state"
    state.mkdir()
    run, commit, tree = "a" * 24, "b" * 40, "c" * 40
    process = SimpleNamespace(is_owned=lambda: True)
    instance = SimpleNamespace(run_id=run, candidate_sha=commit, paths=SimpleNamespace(root=tmp_path, state=state),
                               nats=SimpleNamespace(process=process))
    auth = dict(status="PASS", profile="security-assurance-runner", transport="direct_loopback",
                destructive=False, owner_equivalent=False, credential_values_excluded=True)
    doc = dict(schema_version=1, repository=owner.REPOSITORY, qualification_mode="DEV-PC CANDIDATE",
               run_id=run, candidate_sha=commit, sanitized=True, status="PASS",
               started_at="2025-01-01T00:00:00Z", finished_at="2025-01-01T00:01:00Z", auth_profile=auth,
               candidate_components=dict.fromkeys(("fastapi", "worker", "node_agent", "supervisor"), commit),
               endpoint_classes=dict(api="https_loopback", opa="http_loopback", nats="nats_loopback", webdav="https_loopback"),
               isolation_preflight=dict.fromkeys(("filesystem_root_bound", "destination_not_production",
                   "production_credentials_removed", "production_nats_not_used", "production_pm2_not_used",
                   "synthetic_media_only"), True),
               process_provenance={k: dict(owned=True, running=True, source_tree_verified=True, candidate_sha_bound=True)
                                   for k in ("api", "worker", "node_agent", "supervisor", "opa")},
               cleanup=dict(owned_processes_stopped=True, worktree_removed=True, temporary_root_removed=True,
                            synthetic_principals_revoked=True),
               scenarios=dict(synthetic_authentication=auth,
                   exact_candidate_runtime=dict(status="PASS", api=commit, worker=commit, node_agent=commit, supervisor=commit),
                   owned_worker_crash_recovery=dict(status="PASS", old_pid_owned=True, new_pid_observed=True),
                   nats_restart_reconnect=dict(status="PASS", jetstream_after_restart=True, agent_heartbeat_after_restart=True),
                   isolated_nats_jetstream=dict(status="PASS", probe_stream_run_scoped=True,
                                               durable_consumer_redelivery=True, jetstream=True),
                   resource_budget=dict(status="PASS", budget=dict(measurement="point_in_time_before_cleanup",
                       max_live_owned_processes=8, max_root_bytes=200, max_destination_bytes=50),
                       observed=dict(live_owned_processes=6, runtime_root_bytes=100, destination_bytes=40))))

    def observe_owner():
        doc["isolation_observation_v1"] = owner.QualificationRun._isolation_observation(instance, doc)
        return isolated_recovery(canonical(doc), run, commit, tree)

    assert isolated_recovery(canonical(doc), run, commit, tree)["binding"] == "UNOBSERVED"
    normal = observe_owner()
    assert normal["next"] == "REVIEW_OWNER_RECEIPT" and normal["effects"] == "UNKNOWN"
    assert set(normal["experiments"]) == {"worker-restart", "nats-restart"}
    assert not normal["execution_authorization"]
    doc["cleanup"]["synthetic_principals_revoked"] = False
    partial = observe_owner()
    assert partial["cleanup"] == "PARTIAL" and partial["next"] == "RETAIN_INCOMPLETE"
    assert partial["experiments"]["worker-restart"]["recovery"] == "OBSERVED"
    doc["cleanup"]["synthetic_principals_revoked"] = True
    doc["process_provenance"]["worker"]["owned"] = False
    with pytest.raises(ValueError):
        isolated_recovery(canonical(doc), run, commit, tree)
    assert not observe_owner()["steady"]
    doc["process_provenance"]["worker"]["owned"] = True
    doc["scenarios"]["resource_budget"]["observed"]["runtime_root_bytes"] = 201
    assert observe_owner()["next"] == "RETAIN_INCOMPLETE"
    with pytest.raises(ValueError):
        isolated_recovery(canonical(doc), run, "e" * 40, tree)
    auth["owner_equivalent"] = True
    with pytest.raises(ValueError):
        observe_owner()
    auth["owner_equivalent"] = False
    doc["isolation_preflight"]["production_nats_not_used"] = False
    with pytest.raises(ValueError):
        observe_owner()
    with pytest.raises(ValueError):
        catalog.interpret("newer-write", run, b"", {}, commit, tree)
