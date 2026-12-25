"""Bounded behavioral fixtures for the fixed QTC containment path.

The fixture replaces only the host namespace, cgroup, network and socket
boundaries.  It still executes the launcher probe producer, its fixed request
protocol, the observer-side response checks and the QTC consumer validator.
No protected service, namespace, cgroup, DNS or producer workload is started.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import socket
import sys
import threading

import pytest

ROOT = Path(__file__).resolve().parents[2]
LITE = ROOT / "scripts/dev/lite"
if str(LITE) not in sys.path:
    sys.path.insert(0, str(LITE))

import dev_storage_policy as p
import qualification_containment_launcher as launcher
import qualification_trust_capsule as qtc


RUN_ID = "a" * 32


def _bindings() -> dict:
    value = {
        "allowed_hosts": ["fixture.example"],
        "ipv4": ["192.0.2.10"],
        "ipv6": [],
        "dns_servers": ["192.0.2.53"],
    }
    return {**value, "digest": p.digest(value)}


def test_destination_binding_consumer_accepts_numeric_ip_canonicalization():
    value = {
        "allowed_hosts": ["fixture.example"],
        "ipv4": ["20.250.119.67", "151.101.0.223", "185.199.111.154"],
        "ipv6": [],
        "dns_servers": ["172.19.0.1"],
    }
    value["digest"] = p.digest(value)
    assert qtc._destination_bindings(value) == value


def _policies(tmp_path: Path) -> tuple[dict, dict, dict]:
    namespace = {"device": 11, "inode": 22}
    bindings = _bindings()
    qli_policy = {
        "production_access": False,
        "egress": {
            "allowed_hosts": ["fixture.example"],
            "destination_bindings": bindings,
            "total_seconds": 30,
            "network_namespace": namespace,
            "policy_digest": "b" * 64,
            "launcher_sha256": "c" * 64,
        },
        "resource_scope": {},
    }
    qtc_policy = {"schema_version": "fixture-qtc/v1", "production_access": False}
    containment_scope = {
        "memory_bytes": 1024 * 1024,
        "processes": 8,
        "cpu_max": "1000 100000",
    }
    cgroup = tmp_path / "qualification-cgroup"
    containment = {
        "network_namespace": namespace,
        "cgroup_parent": str(cgroup),
        "resource_scope": containment_scope,
        "resource_scope_digest": p.digest(containment_scope),
        "cgroup_identity": "d" * 64,
    }
    return qli_policy, qtc_policy, containment


def _install_probe_fixtures(monkeypatch, containment: dict) -> None:
    monkeypatch.setattr(qtc, "_namespace_identity",
                        lambda: containment["network_namespace"])
    monkeypatch.setattr(qtc, "_cgroup_identity",
                        lambda _path: containment["cgroup_identity"])
    monkeypatch.setattr(
        launcher, "_descendant_probe",
        lambda policy, expected: policy["cgroup_parent"] == containment["cgroup_parent"]
        and expected == containment["network_namespace"],
    )
    monkeypatch.setattr(launcher, "_network_probe", lambda _policy: {
        "approved_connectivity": True,
        "dns_contained": True,
        "redirects_contained": True,
        "destination_restriction": True,
        "host_isolation": True,
        "production_isolation": True,
        "probe_host": "fixture.example",
        "evidence_dimensions": {
            "configured_policy": {
                "allowed_hosts_digest": p.digest(["fixture.example"]),
                "destination_bindings_digest": p.digest(_bindings()),
                "network_namespace": containment["network_namespace"],
                "production_access": False,
                "egress_policy_digest": "b" * 64,
            },
            "application_behavior": {
                "approved_destination_reached": True,
                "redirect_rejected": True,
                "unapproved_destination_rejected": True,
                "sanitized_environment": True,
            },
            "effective_native_enforcement": {
                "status": "observed",
                "reason": "fixture native readback",
                "destination_denial_observed": True,
                "dns_denial_observed": True,
                "production_route_denial_observed": True,
            },
        },
    })
    monkeypatch.setattr(
        launcher, "_native_enforcement_observation",
        lambda _policy, _containment: {
            "status": "observed",
            "reason": "fixture native readback",
            "destination_denial_observed": True,
            "dns_denial_observed": True,
            "production_route_denial_observed": True,
        },
    )
    monkeypatch.setattr(
        launcher.resource, "getrlimit",
        lambda kind: (8, 8) if kind == launcher.resource.RLIMIT_NPROC else (1, 1),
    )
    monkeypatch.setattr(launcher, "_resource_scope_observed", lambda _value: True)
    monkeypatch.setattr(
        launcher, "require_effective",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("behavioral probe must not require its own result")),
    )


def _serve_once(monkeypatch, tmp_path: Path, response_factory, captured: dict) -> None:
    path = tmp_path / "containment.sock"
    monkeypatch.setattr(launcher, "LAUNCHER_SOCKET_PATH", path)
    ready = threading.Event()

    def serve() -> None:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
            server.bind(str(path))
            server.listen(1)
            ready.set()
            with server.accept()[0] as connection:
                request = launcher._receive(connection)
                captured["request"] = request
                launcher._send(connection, response_factory(request))

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    assert ready.wait(2)
    captured["thread"] = thread


def test_fixed_probe_generates_effective_evidence_without_recursive_admission(
    monkeypatch, tmp_path
):
    qli_policy, qtc_policy, containment = _policies(tmp_path)
    _install_probe_fixtures(monkeypatch, containment)
    result = launcher.behavioral_probe(
        qli_policy, RUN_ID, containment=containment,
        qtc_digest=p.digest(qtc_policy), qli_digest=p.digest(qli_policy),
    )
    assert result["status"] == "observed"
    assert result["probe_id"] == launcher.CONTAINMENT_PROBE_ID
    assert result["child_processes_contained"] is True
    assert result["descendants_contained"] is True
    assert result["resource_scope_digest"] == containment["resource_scope_digest"]


def test_resource_scope_readback_requires_exact_fixed_controls(tmp_path):
    scope = {"memory_bytes": 1024, "processes": 8, "cpu_max": "1000 100000"}
    for name, value in {
        "memory.max": "1024",
        "memory.swap.max": "0",
        "pids.max": "8",
        "cpu.max": "1000 100000",
    }.items():
        (tmp_path / name).write_text(value, encoding="ascii")
    containment = {"cgroup_parent": str(tmp_path), "resource_scope": scope}
    assert launcher._resource_scope_observed(containment) is True
    (tmp_path / "pids.max").write_text("9", encoding="ascii")
    assert launcher._resource_scope_observed(containment) is False


def test_executor_nproc_limit_preserves_existing_uid_thread_headroom(monkeypatch):
    calls = {}
    monkeypatch.setattr(launcher.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(launcher.os, "getuid", lambda: 1000)
    monkeypatch.setattr(launcher, "_uid_thread_count", lambda _uid: 172)
    monkeypatch.setattr(
        launcher.resource, "getrlimit", lambda _kind: (31587, 31587))
    monkeypatch.setattr(
        launcher.resource, "setrlimit", lambda kind, value: calls.setdefault(kind, value))

    launcher._limits({
        "resource_scope": {"producer_max_file_bytes": launcher.MAX_FETCH,
                           "producer_max_processes": 128},
        "egress": {"total_seconds": 900},
    })

    assert calls[launcher.resource.RLIMIT_NPROC] == (300, 300)


def test_root_probe_keeps_signed_nproc_readback(monkeypatch):
    calls = {}
    monkeypatch.setattr(launcher.os, "geteuid", lambda: 0)
    monkeypatch.setattr(
        launcher.resource, "setrlimit", lambda kind, value: calls.setdefault(kind, value))

    launcher._limits({
        "resource_scope": {"producer_max_file_bytes": launcher.MAX_FETCH,
                           "producer_max_processes": 128},
        "egress": {"total_seconds": 900},
    })

    assert calls[launcher.resource.RLIMIT_NPROC] == (128, 128)


def test_observer_request_exercises_fixed_generation_and_consumption(monkeypatch, tmp_path):
    qli_policy, qtc_policy, containment = _policies(tmp_path)
    _install_probe_fixtures(monkeypatch, containment)
    qli_digest = p.digest(qli_policy)
    qtc_digest = p.digest(qtc_policy)
    captured = {}

    def response(request):
        return launcher.behavioral_probe(
            qli_policy, request["run_id"], containment=containment,
            qtc_digest=qtc_digest, qli_digest=qli_digest,
        )

    _serve_once(monkeypatch, tmp_path, response, captured)
    result = launcher.request_behavioral_probe(
        qli_policy, qli_digest, qtc_policy, qtc_digest, RUN_ID)
    captured["thread"].join(timeout=2)
    assert result["status"] == "observed"
    assert set(captured["request"]) == {
        "schema_version", "operation", "policy_digest", "qli_policy_digest",
        "probe_id", "run_id",
    }
    assert "command" not in captured["request"]
    assert "argv" not in captured["request"]
    assert "url" not in captured["request"]


def test_failed_probe_response_is_rejected(monkeypatch, tmp_path):
    qli_policy, qtc_policy, _containment = _policies(tmp_path)
    qli_digest = p.digest(qli_policy)
    qtc_digest = p.digest(qtc_policy)
    captured = {}

    def response(_request):
        return {
            "schema_version": launcher.LAUNCHER_PROTOCOL,
            "status": "blocked",
            "returncode": 2,
            "stdout": "",
            "stderr": "UUNUX1BST0JFX0ZBSUxFRA",
            "sanitized": True,
        }

    _serve_once(monkeypatch, tmp_path, response, captured)
    with pytest.raises(launcher.LauncherError, match="QTC_PROBE_EFFECTIVE_CONTAINMENT_FAILED"):
        launcher.request_behavioral_probe(
            qli_policy, qli_digest, qtc_policy, qtc_digest, RUN_ID)
    captured["thread"].join(timeout=2)


def test_containment_dimensions_require_independent_native_readback_before_final_acceptance():
    provisional = {
        "configured_policy": {
            "allowed_hosts_digest": "a" * 64,
            "destination_bindings_digest": "b" * 64,
            "network_namespace": {"device": 1, "inode": 2},
            "production_access": False,
            "egress_policy_digest": "c" * 64,
        },
        "application_behavior": {
            "approved_destination_reached": True,
            "redirect_rejected": True,
            "unapproved_destination_rejected": True,
            "sanitized_environment": True,
        },
        "effective_native_enforcement": {
            "status": "not_observed",
            "reason": "native readback is performed by the independent observer",
            "destination_denial_observed": False,
            "dns_denial_observed": False,
            "production_route_denial_observed": False,
        },
    }
    assert qtc._validate_containment_dimensions(
        provisional, require_native_observed=False) == provisional
    with pytest.raises(qtc.QTCError, match="QTC_CONTAINMENT_EVIDENCE_DIMENSIONS_INVALID"):
        qtc._validate_containment_dimensions(provisional)

    provisional["effective_native_enforcement"] = {
        "status": "observed",
        "reason": "fixed-reserved-native-denials-observed",
        "destination_denial_observed": True,
        "dns_denial_observed": True,
        "production_route_denial_observed": True,
    }
    assert qtc._validate_containment_dimensions(provisional) == provisional


def _checked_observation(tmp_path: Path) -> tuple[dict, dict, dict, str, datetime]:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    run_id = "e" * 32
    namespace = {"device": 31, "inode": 32}
    bindings = _bindings()
    resource_scope = "f" * 64
    cgroup_identity = "1" * 64
    policy = {"fixture": "qtc"}
    qli_digest = "2" * 64
    checked = {
        "containment": {
            "network_namespace": namespace,
            "network_namespace_path": "/run/netns/pocketlab-qualification",
            "cgroup_identity": cgroup_identity,
            "cgroup_parent": str(tmp_path / "cgroup"),
            "launcher_sha256": "3" * 64,
            "enforcement_config_sha256": "4" * 64,
            "resource_scope_digest": resource_scope,
            "destination_bindings": bindings,
            "allowed_hosts": ["fixture.example"],
            "freshness_seconds": 60,
            "observer_public_key": "5" * 64,
        },
        "services": {"containment_observer": {"uid": 1234}},
    }
    behavioral = {
        "status": "observed",
        "probe_id": qtc.CONTAINMENT_PROBE_ID,
        "run_id": run_id,
        "qtc_policy_digest": p.digest(policy),
        "qli_policy_digest": qli_digest,
        "network_namespace": namespace,
        "cgroup_identity": cgroup_identity,
        "resource_scope_digest": resource_scope,
        "destination_bindings_digest": p.digest(bindings),
        "observed_at": qtc._utc(now),
        "structural_readback_digest": "6" * 64,
        "child_processes_contained": True,
        "descendants_contained": True,
        "approved_connectivity": True,
        "dns_contained": True,
        "redirects_contained": True,
        "destination_restriction": True,
        "host_isolation": True,
        "production_isolation": True,
        "resource_scope_observed": True,
        "evidence_dimensions": {
            "configured_policy": {
                "allowed_hosts_digest": p.digest(["fixture.example"]),
                "destination_bindings_digest": p.digest(bindings),
                "network_namespace": namespace,
                "production_access": False,
                "egress_policy_digest": "9" * 64,
            },
            "application_behavior": {
                "approved_destination_reached": True,
                "redirect_rejected": True,
                "unapproved_destination_rejected": True,
                "sanitized_environment": True,
            },
            "effective_native_enforcement": {
                "status": "observed",
                "reason": "fixture native readback",
                "destination_denial_observed": True,
                "dns_denial_observed": True,
                "production_route_denial_observed": True,
            },
        },
    }
    value = {
        "schema_version": "pocketlab-lite.qtc-containment-observation/v1",
        "observation_id": "7" * 32,
        "run_id": run_id,
        "host_identity": "8" * 64,
        "network_namespace": namespace,
        "network_namespace_path": "/run/netns/pocketlab-qualification",
        "cgroup_identity": cgroup_identity,
        "launcher_sha256": "3" * 64,
        "enforcement_config_sha256": "4" * 64,
        "policy_digest": p.digest(policy),
        "qli_policy_digest": qli_digest,
        "observed_at": qtc._utc(now),
        "fresh_until": qtc._utc(now + timedelta(seconds=30)),
        "freshness_seconds": 60,
        "allowed_hosts": ["fixture.example"],
        "destination_bindings": bindings,
        "observation_level": "behaviorally_observed",
        "behavioral_evidence": behavioral,
        "child_processes_contained": True,
        "dns_contained": True,
        "redirects_contained": True,
        "production_access": False,
        "resource_scope_digest": resource_scope,
        "observer_uid": 1234,
        "observer_key_id": "fixture-observer",
        "signature": "fixture-signature",
        "sanitized": True,
    }
    return policy, checked, value, run_id, now


def test_qtc_consumer_accepts_bound_behavior_and_rejects_incomplete_behavior(
    monkeypatch, tmp_path
):
    policy, checked, value, run_id, now = _checked_observation(tmp_path)
    p.validate_schema("qtc-containment-observation", value)
    monkeypatch.setattr(qtc, "_containment_record", lambda *_args: value)
    monkeypatch.setattr(qtc, "_host_identity", lambda: value["host_identity"])
    monkeypatch.setattr(qtc, "_namespace_identity", lambda: value["network_namespace"])
    monkeypatch.setattr(qtc, "_cgroup_identity", lambda _path: value["cgroup_identity"])
    monkeypatch.setattr(qtc, "_verify_signature", lambda *_args, **_kwargs: None)
    accepted = qtc.verify_containment(policy, checked, "2" * 64, run_id, now=now)
    assert accepted["status"] == "FRESH_AND_RUN_BOUND"

    value["behavioral_evidence"]["descendants_contained"] = False
    with pytest.raises(qtc.QTCError, match="QTC_CONTAINMENT_BEHAVIORAL_EVIDENCE_INVALID"):
        qtc.verify_containment(policy, checked, "2" * 64, run_id, now=now)


@pytest.mark.parametrize("change,code", [
    ("wrong_run", "QTC_CONTAINMENT_RUN_BINDING_INVALID"),
    ("future", "QTC_CONTAINMENT_OBSERVATION_STALE"),
    ("structural", "QTC_CONTAINMENT_BEHAVIORAL_EVIDENCE_INVALID"),
])
def test_qtc_consumer_rejects_wrong_run_future_and_structural_only(
    monkeypatch, tmp_path, change, code
):
    policy, checked, value, run_id, now = _checked_observation(tmp_path)
    monkeypatch.setattr(qtc, "_containment_record", lambda *_args: value)
    monkeypatch.setattr(qtc, "_host_identity", lambda: value["host_identity"])
    monkeypatch.setattr(qtc, "_namespace_identity", lambda: value["network_namespace"])
    monkeypatch.setattr(qtc, "_cgroup_identity", lambda _path: value["cgroup_identity"])
    monkeypatch.setattr(qtc, "_verify_signature", lambda *_args, **_kwargs: None)
    if change == "wrong_run":
        value["behavioral_evidence"]["run_id"] = "9" * 32
        value["policy_digest"] = "8" * 64
        value["behavioral_evidence"]["qtc_policy_digest"] = "8" * 64
        value["behavioral_evidence"]["qli_policy_digest"] = "7" * 64
    elif change == "future":
        future = now + timedelta(seconds=30)
        value["observed_at"] = qtc._utc(future)
        value["behavioral_evidence"]["observed_at"] = value["observed_at"]
    else:
        value["behavioral_evidence"] = {
            "status": "not_observed",
            "reason": "fixed launcher behavioral probe required",
            "structural_readback_digest": "6" * 64,
        }
    with pytest.raises(qtc.QTCError, match=code):
        qtc.verify_containment(policy, checked, "2" * 64, run_id, now=now)


def test_qtc_consumer_refreshes_observation_bound_to_another_run(monkeypatch, tmp_path):
    policy, checked, value, run_id, now = _checked_observation(tmp_path)
    qli_policy = {"checkout": str(tmp_path)}
    replacement_run_id = "b" * 32
    calls = []
    results = iter([
        qtc.QTCError("QTC_CONTAINMENT_RUN_BINDING_INVALID"),
        {"status": "FRESH_AND_RUN_BOUND", "run_id": replacement_run_id},
    ])

    monkeypatch.setattr(qtc, "require_complete_qli_policy", lambda _policy: None)
    monkeypatch.setattr(qtc.p, "digest", lambda value: "2" * 64)
    monkeypatch.setattr(
        qtc,
        "load_provisioning_policy",
        lambda *_args, **_kwargs: (policy, "2" * 64, checked),
    )

    def fake_verify(*_args, **_kwargs):
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(qtc, "verify_containment", fake_verify)
    monkeypatch.setattr(
        qtc,
        "request_containment_observation",
        lambda _policy, digest, requested_run_id: calls.append((digest, requested_run_id)),
    )

    assert qtc.require_run_containment(qli_policy, replacement_run_id) == {
        "status": "FRESH_AND_RUN_BOUND", "run_id": replacement_run_id
    }
    assert calls == [("2" * 64, replacement_run_id)]


def test_qtc_consumer_refreshes_observation_from_previous_policy_generation(
    monkeypatch, tmp_path
):
    policy, checked, value, run_id, now = _checked_observation(tmp_path)
    qli_policy = {"checkout": str(tmp_path)}
    replacement_run_id = "c" * 32
    calls = []
    results = iter([
        qtc.QTCError("QTC_CONTAINMENT_BEHAVIORAL_EVIDENCE_INVALID"),
        {"status": "FRESH_AND_RUN_BOUND", "run_id": replacement_run_id},
    ])
    monkeypatch.setattr(qtc, "require_complete_qli_policy", lambda _policy: None)
    monkeypatch.setattr(qtc.p, "digest", lambda value: "2" * 64)
    monkeypatch.setattr(
        qtc,
        "load_provisioning_policy",
        lambda *_args, **_kwargs: (policy, "2" * 64, checked),
    )

    def fake_verify(*_args, **_kwargs):
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(qtc, "verify_containment", fake_verify)
    monkeypatch.setattr(
        qtc,
        "request_containment_observation",
        lambda _policy, digest, requested_run_id: calls.append((digest, requested_run_id)),
    )
    assert qtc.require_run_containment(qli_policy, replacement_run_id) == {
        "status": "FRESH_AND_RUN_BOUND", "run_id": replacement_run_id
    }
    assert calls == [("2" * 64, replacement_run_id)]
