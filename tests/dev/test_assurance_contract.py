"""Bounded disposable prepare seams. Never create a real reservation, trust or service."""
import copy
from io import BytesIO
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_contract as app
from assurance_source import canonical, digest
import dev_storage_admission as admission
import dev_storage_reservation as slots
import qualification_controller as controller

BASE, HEAD, D = "1"*40, "2"*40, "3"*64
FENCE = dict(workspace=D, predecessor=D, coordinated=False, destinations=D)


@pytest.fixture
def proposal(monkeypatch):
    for key in app.CONTROLS:
        monkeypatch.delenv(key, raising=False)
    for key in ("ENVIRONMENT", "HARNESS_ENABLED", "HARNESS_DESTRUCTIVE", "QUALIFICATION_OWNER"):
        monkeypatch.delenv("POCKETLAB_" + key, raising=False)
    source = dict(candidate_commit=HEAD, candidate_tree="3"*40, base_commit=BASE, base_tree="4"*40,
                  checkout="MATCH", workspace_state="CLEAN", repository="local-root",
                  untracked=False, shallow=False, ignored=True)
    def build(*args):
        return dict(plan_id=D, source=source, uncertainties=[], change_fingerprint=D,
                    inputs=dict(impact=D, lanes=D, policy=D),
                    lanes=[dict(id="controller", route=app.LANE.task, owner="tasks/Taskfile.lite.yml")])
    monkeypatch.setattr(app, "build", build)
    monkeypatch.setattr(app, "boundary", lambda root: FENCE)
    monkeypatch.setattr(app, "environment", lambda root: dict(
        system="linux", architecture="x86_64", versions={k: "1.0" for k in ("node", "git", "task", "npm", "python")},
        binaries={k: D for k in ("node", "npm", "python", "git", *app.BINARIES)}, python_packages=D,
        installed_lock=D, locks={k: D for k in app.LOCKS}, browser_java_fonts="NOT_APPLICABLE",
        service_versions="CONTENT_DIGEST", locale_timezone="NOT_PINNED"))
    monkeypatch.setattr(app, "capacity", lambda *a: dict(status="VERIFIED", reasons=[], reservation="none",
                        physical="NOT_APPLICABLE", boundaries=[{"boundary": "filesystem"}]))
    monkeypatch.setattr(slots.capacity, "platform_kind", lambda: "linux")
    return app.propose(ROOT, BASE, HEAD)


def request():
    return dict(baseline_sha=BASE, candidate_sha=HEAD, run_root=None, evidence_dir=None,
                npm_bin=None, nats_bin=None, caddy_bin=None, opa_bin=None, ttl_minutes=app.TTL)


def test_exact_round_trip_and_no_grant(proposal, monkeypatch):
    monkeypatch.setenv("LANG", "other")
    monkeypatch.setenv("HOSTNAME", "never-render")
    assert app.verify(ROOT, proposal, BASE, HEAD) == proposal
    assert app.prepare_input(ROOT, SimpleNamespace(**request()), BytesIO(canonical(proposal))) == proposal
    assert b"never-render" not in canonical(proposal)
    assert not proposal["execution_authorization"]
    assert proposal["authority"]["synthetic_owner"] is False
    assert proposal["outputs"]["package"] == "UNKNOWN_UNTIL_VERIFIED"
    assert proposal["resources"]["peak_bytes"] == slots.PEAKS[app.CONTROLLER][0]


@pytest.mark.parametrize("parts,replacement", [
    (("schema_version",), "future/v2"), (("plan_id",), "7"*64),
    (("source", "candidate_tree"), "7"*40), (("source", "base_commit"), HEAD),
    (("inputs", "policy"), "7"*64), (("invocation", "task"), "lite:test:android"),
    (("invocation", "route"), "../other"), (("authority", "approval"), "issued"),
    (("isolation", "target"), "production"), (("environment", "versions", "node"), "99"),
    (("environment", "binaries", "opa"), "0"*64), (("environment", "locks", "package.json"), None),
    (("resources", "peak_bytes"), 1), (("resources", "fence", "workspace"), "5"*64),
    (("fixtures", app.FIXTURES[0]), "1"*64), (("outputs", "package"), "0"*64),
    (("execution_authorization",), True), (("extra",), "unknown"),
])
def test_even_resealed_substitution_rejected(proposal, parts, replacement):
    value = copy.deepcopy(proposal)
    row = value
    for k in parts[:-1]:
        row = row[k]
    row[parts[-1]] = replacement
    value.pop("contract_id")
    value["contract_id"] = digest(value)
    with pytest.raises(ValueError):
        app.verify(ROOT, value, BASE, HEAD)


@pytest.mark.parametrize("raw", [b"{}", b'{"x":1,"x":1}', b" " * 262145, b"{}\n\n", b"null"])
def test_malformed_never_enters_controller(monkeypatch, raw):
    monkeypatch.setattr(controller, "_runner", lambda: pytest.fail("legacy fallback"))
    with pytest.raises(controller.QualificationControllerError, match="proposal"):
        controller.prepare(**request(), assurance_stream=BytesIO(raw))


@pytest.mark.parametrize("state", ["UNKNOWN", "BLOCKED", "PARTIAL"])
def test_capacity_recheck_and_production_guard(proposal, monkeypatch, state):
    monkeypatch.setattr(app, "capacity", lambda *a: dict(status=state, physical="UNKNOWN",
                        reservation="active", reasons=["P5_R04_SHARED_SLOT_BUSY"], boundaries=[]))
    with pytest.raises(ValueError):
        app.verify(ROOT, proposal, BASE, HEAD)
    monkeypatch.setenv("POCKETLAB_ENVIRONMENT", "production")
    with pytest.raises(ValueError, match="LOCAL_PROFILE"):
        app.propose(ROOT, BASE, HEAD)


def test_replay_and_admission_race(proposal, monkeypatch):
    monkeypatch.setattr(app, "boundary", lambda root: {**FENCE, "predecessor": "5"*64})
    with pytest.raises(ValueError, match="STALE"):
        app.verify(ROOT, proposal, BASE, HEAD)
    before = slots.slot_fingerprint(D, None)
    slots._check_predecessor(before, D, None)
    for state in ("active", "completed", "retained_incomplete", "abandoned"):
        with pytest.raises(ValueError, match="PREDECESSOR_CHANGED"):
            slots._check_predecessor(before, D, {"state": state})


def test_controller_requests_existing_admission_exactly_once(proposal, monkeypatch, tmp_path):
    commands, directories = [], []
    monkeypatch.setattr(controller, "_runner", lambda: object())
    monkeypatch.setattr(controller, "_git", lambda root, *args: "" if "status" in args else HEAD)
    monkeypatch.setattr(controller, "_ensure_private_run_root", directories.append)
    monkeypatch.setattr(admission, "tool_paths", lambda **kwargs: [tmp_path])
    def denied(root, producer, paths, **kwargs):
        commands.append((producer, kwargs))
        raise ValueError("existing refusal")
    monkeypatch.setattr(admission, "require_if_selected", denied)
    for opt_in in (True, False):
        kwargs = {"assurance_stream": BytesIO(canonical(proposal))} if opt_in else {}
        with pytest.raises(ValueError, match="existing refusal"):
            controller.prepare(**request(), **kwargs)
        assert len(directories) == (0 if opt_in else 1)
    assert [key for key, _ in commands] == [app.CONTROLLER] * 2
    assert commands[0][1]["predecessor"] == D and commands[0][1]["recovery"]
    assert "predecessor" not in commands[1][1]
    assert commands[0][1]["scope"] != commands[1][1]["scope"]
    assert not list(tmp_path.iterdir())


def test_scope_restrictions_and_claim(proposal):
    for key, value in (("run_root", ROOT), ("opa_bin", "/other"), ("ttl_minutes", 9),
                       ("evidence_dir", ROOT), ("candidate_sha", BASE)):
        args = SimpleNamespace(**{**request(), key: value})
        with pytest.raises(ValueError):
            app.prepare_input(ROOT, args, BytesIO(canonical(proposal)))
    run = "a"*24
    record = dict(reservation_created=True, producer_id=app.CONTROLLER, workspace=D, source_head=HEAD,
                  source_tree="3"*40, scope=digest(run), r03_binding_digest=D, admission_mode="full-peak",
                  peak_bytes=slots.PEAKS[app.CONTROLLER][0], peak_inodes=slots.PEAKS[app.CONTROLLER][1])
    app.claim(proposal, record, run)
    for key in ("producer_id", "scope", "source_tree", "workspace", "r03_binding_digest", "peak_inodes"):
        with pytest.raises(ValueError):
            app.claim(proposal, {**record, key: None}, run)
    for malformed in ("foreign", "0" * 63, "0" * 65):
        with pytest.raises(ValueError):
            app.claim(proposal, {**record, "r03_binding_digest": malformed}, run)


def test_guarded_recheck_does_not_bypass_storage(proposal, monkeypatch, tmp_path):
    proof = dict(proposal=proposal, contract_id=proposal["contract_id"], packages={"candidate": D})
    run = dict(assurance=proof, candidate_sha=HEAD, baseline_sha=BASE, run_id="f"*24,
               p5_reservation_id="e"*32, paths_resolved={"manifest": tmp_path / "manifest", "evidence": tmp_path})
    calls = []
    monkeypatch.setattr(app, "observe_run", lambda *a: copy.deepcopy(proof))
    monkeypatch.setattr(admission, "recheck", lambda *a, **kw: calls.append((a[1], a[2], kw)))
    monkeypatch.setattr(admission, "tool_paths", lambda **kw: [])
    controller._recheck_storage_admission(run)
    assert calls[0][0] == app.CONTROLLER and calls[0][1]["reservation_id"] == "e"*32
    assert calls[0][2]["scope"] == run["run_id"]
    monkeypatch.setattr(app, "observe_run", lambda *a: {**proof, "packages": {}})
    with pytest.raises(controller.QualificationControllerError):
        controller._recheck_storage_admission(run)
    assert len(calls) == 1 and run["assurance"] == proof


def test_bounded_file_access_and_preservation(tmp_path):
    path = tmp_path / "owned"
    path.write_bytes(b"1234")
    link = tmp_path / "link"
    link.symlink_to(path)
    assert app.file_hash(path) == digest(b"1234")
    for p in (link, path, tmp_path):
        with pytest.raises(ValueError):
            app.file_hash(p, 3)
    assert path.read_bytes() == b"1234"


def test_profile_and_purpose_match_backend(proposal):
    # Inspect constants without importing an application or bootstrapping a principal.
    import ast
    source = ROOT / "pocket-lab-final-structure/runtime/api_fastapi/services/lite_harness.py"
    assignments = {node.targets[0].id: node.value.value for node in ast.parse(source.read_text()).body
                   if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                   and isinstance(node.value, ast.Constant)}
    scope = proposal["authority"]
    assert scope["profile"] == controller.QUALIFICATION_ASSURANCE_PROFILE == assignments["HARNESS_BOOTSTRAP_PROFILE"]
    assert scope["purpose"] == assignments["HARNESS_BOOTSTRAP_PURPOSE"]
    assert scope["environment"] == assignments["HARNESS_RUNTIME_ENVIRONMENT"]
    assert scope["approval"] == "NOT_ISSUED" and not scope["production"] and not scope["synthetic_owner"]


def test_receipt_binds_prepared_bytes_and_retains_failed_evidence(proposal, monkeypatch, tmp_path):
    from contextlib import nullcontext
    root = tmp_path.resolve()
    run_id = "7"*24
    native = root / app.RUNS / run_id
    (native / "bin").mkdir(parents=True, mode=0o700)
    binaries = {key: native / "bin" / name for key, name in app.BINARIES.items()}
    node = root / "node"
    for key, path in {**binaries, "node": node}.items():
        path.write_bytes(key.encode())
        proposal["environment"]["binaries"][key] = digest(key.encode())
    pm2 = native / "bin/pm2"
    fixture = app.DEV + "qualification_pm2.py"
    pm2.write_bytes((ROOT / fixture).read_bytes())
    proposal.pop("contract_id")
    proposal["contract_id"] = digest(proposal)
    slot = dict(state="active", producer=app.CONTROLLER, producer_id=slots.canonical_producer(app.CONTROLLER),
                reservation_id="8"*32, scope=digest(run_id), source_head=HEAD, source_tree="3"*40,
                recovery={"run_id": run_id})
    monkeypatch.setattr(slots, "gate", lambda root, *, shared: nullcontext((1, D)) if shared else pytest.fail())
    monkeypatch.setattr(slots, "current", lambda *a: slot)
    monkeypatch.setattr(app, "tool_paths", lambda: {"node": node})
    run = dict(run_id=run_id, run_root=str(native), baseline_sha=BASE, candidate_sha=HEAD,
               production_execution=False, p5_r03=True, p5_reservation_id=slot["reservation_id"],
               p4_storage_owner_digest=D, ports={}, node=str(node), pm2={"path": str(pm2)},
               paths=dict(evidence="evidence", manifest="qualification-run.json"),
               binaries={k: str(v) for k, v in binaries.items()}, package={})
    for key, sha in (("baseline", BASE), ("candidate", HEAD)):
        run["package"][key] = {}
        for kind, path in (("artifact", native / (key + "-package/backend-artifact") /
                             ("pocketlab-lite-backend-" + sha + ".zip")),
                           ("pwa", native / (key + "-assets/assets/dist.zip"))):
            path.parent.mkdir(parents=True)
            path.write_bytes((kind + sha).encode())
            run["package"][key][kind] = dict(status="verified", source_commit=sha,
                                             artifact_sha256=digest(path.read_bytes()))
    receipt = app.observe_run(root, run, proposal)
    assert len(receipt["packages"]) == 4 and receipt["contract_id"] == proposal["contract_id"]
    assert not receipt["execution_authorization"] and receipt["reservation_digest"] == digest(slot["reservation_id"])
    changed = native / "candidate-assets/assets/dist.zip"
    changed.write_bytes(b"retained")
    with pytest.raises(ValueError, match="PACKAGE_CHANGED"):
        app.observe_run(root, run, proposal)
    assert changed.read_bytes() == b"retained" and slot["state"] == "active"
    slot["recovery"]["run_id"] = "9"*24
    with pytest.raises(ValueError, match="CONTRACT_MISMATCH"):
        app.observe_run(root, run, proposal)


def test_private_manifest_atomic_replacement_preserves_prior(tmp_path, monkeypatch, proposal):
    import json
    import stat
    path = tmp_path / "qualification-run.json"
    first = {"assurance": {"contract_id": proposal["contract_id"]}}
    controller._atomic_json(path, first)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    def interrupted(staged, destination):
        assert destination == path and staged.parent == tmp_path
        assert stat.S_IMODE(staged.stat().st_mode) == 0o600
        raise OSError("fixture interruption")
    monkeypatch.setattr(controller.os, "replace", interrupted)
    with pytest.raises(OSError, match="interruption"):
        controller._atomic_json(path, {"assurance": {}})
    assert json.loads(path.read_bytes()) == first
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("seed", (682, 683, 1701))
def test_assurance_diagnostics_never_replace_admission(proposal, seed, record_property, monkeypatch):
    from assurance_invariants import example, sequence
    from assurance_trace import observe
    from assurance_inputs import controller as read_controller

    run = "e" * 24
    valid = dict(reservation_created=True, producer_id=app.CONTROLLER, workspace=D,
                 source_head=HEAD, source_tree="3"*40, scope=digest(run), r03_binding_digest=D,
                 admission_mode="full-peak", peak_bytes=slots.PEAKS[app.CONTROLLER][0],
                 peak_inodes=slots.PEAKS[app.CONTROLLER][1])
    fields = ("workspace", "source_tree", "scope", "r03_binding_digest", "peak_bytes",
              "r04_transaction_id", "admission_mode")
    steps = sequence(seed, tuple(range(len(fields))), tuple(range(len(fields))))
    with example("INV-07", seed, steps, record_property) as (scope, actions):
        for i in actions:
            bad = dict(valid, trace_id=scope.run, execution_authorization=True,
                       **{fields[i]: "foreign"})
            with pytest.raises(ValueError):
                app.claim(proposal, bad, run)
            observe(scope, "runner", "BLOCKED", reason="REFUSED")
        app.claim(proposal, valid, run)
        assert proposal["execution_authorization"] is False
        monkeypatch.setattr("assurance_inputs.checkout", lambda *a: (HEAD, "3"*40))
        receipt = dict(schema="pocketlab.coordinated-runtime-qualification/v2", run_id=run,
                       candidate_sha=HEAD, baseline_sha=BASE, production_execution=False, status="BLOCKED",
                       assurance=dict(schema_version="assurance-observation/v1", proposal=proposal,
                                      run_id=run, execution_authorization=False, contract_id=proposal["contract_id"]))
        assert read_controller(ROOT, receipt, run)[-2:] == (proposal["contract_id"], proposal["plan_id"])
        receipt["assurance"]["run_id"] = "c"*24
        with pytest.raises(ValueError):
            read_controller(ROOT, receipt, run)
