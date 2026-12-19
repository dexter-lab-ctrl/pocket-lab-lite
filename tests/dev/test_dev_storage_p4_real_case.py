"""Source-authored isolated real producer lane admission; no producer execution."""
import importlib.util
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import dev_storage_policy as p
import dev_storage_real_case as real
import dev_storage_case_evidence as cases
import dev_storage_references as references


def test_real_lane_requires_explicit_isolation(tmp_path, monkeypatch):
    monkeypatch.delenv("POCKETLAB_P4_REAL_CASE", raising=False)
    with pytest.raises(p.PolicyError, match="P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED"):
        real.observe(tmp_path, "browser")


def test_unknown_lane_fails_closed():
    with pytest.raises(p.PolicyError, match="P4_REAL_CASE_EXPLICIT_ISOLATION_REQUIRED"):
        real.observe(p.ROOT, "runtime")


def test_coordinated_runtime_keeps_approved_driver_python_for_detached_root(tmp_path, monkeypatch):
    path = ROOT / "scripts/dev/lite/run-coordinated-runtime-qualification.py"
    spec = importlib.util.spec_from_file_location("pocketlab_coordinated_runtime_qualification", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    driver_dir = tmp_path / "qualification-bin"
    driver_dir.mkdir()
    driver = driver_dir / "python3"
    driver.symlink_to("/usr/bin/python3")
    monkeypatch.setattr(module.sys, "executable", str(driver))

    env = module._environment(
        tmp_path / "detached-root",
        "a" * 24,
        "b" * 40,
        {"api": 1, "caddy": 2, "nats": 3, "monitor": 4, "opa": 5},
        {"nats": Path("/opt/nats/nats-server"), "caddy": Path("/opt/caddy/caddy"), "opa": Path("/opt/opa/opa")},
        Path("/opt/node/bin/node"),
    )

    assert str(driver_dir) in env["PATH"].split(":")


def test_qualification_scratch_override_requires_private_external_directory(tmp_path, monkeypatch):
    root = tmp_path / "pocketlab-p4-qualification-test"
    scratch = tmp_path / "p4-scratch"
    root.mkdir(mode=0o700)
    scratch.mkdir(mode=0o700)
    monkeypatch.setenv("POCKETLAB_P4_QUALIFICATION_TMPDIR", str(scratch))
    assert real.qualification_scratch(root) == scratch.resolve()
    scratch.chmod(0o755)
    with pytest.raises(p.PolicyError, match="P4_REAL_CASE_SCRATCH_INVALID"):
        real.qualification_scratch(root)


def test_real_producer_hardens_owned_state_parent(tmp_path):
    root = tmp_path / "pocketlab-p4-qualification-state"
    root.mkdir(mode=0o700)
    state = root / ".pocketlab-dev"
    state.mkdir(mode=0o755)

    real.ensure_private_state_root(root)

    assert state.stat().st_mode & 0o077 == 0


def test_real_producer_hardens_owned_state_tmp_for_lifecycle_accounting(tmp_path):
    root = tmp_path / "pocketlab-p4-qualification-state"
    root.mkdir(mode=0o700)
    state = root / ".pocketlab-dev"
    state.mkdir(mode=0o700)
    scratch = state / "tmp"
    scratch.mkdir(mode=0o755)

    real.ensure_private_state_root(root)

    assert scratch.stat().st_mode & 0o077 == 0


def test_standard_docs_producer_uses_explicit_bounded_real_profile():
    source = (ROOT / "scripts/dev/lite/run-docs-tests.py").read_text(encoding="utf-8")
    assert 'POCKETLAB_P4_REAL_CASE' in source
    assert '"--grep"' in source
    assert "documentation portal navigation, theme, search, and accessibility" in source


def test_consumer_leases_require_private_namespace_leaf_only(tmp_path):
    """Shared evidence parents may be 755 while the producer namespace is private."""
    from dev_storage_fs import absolute_dir

    base = ".pocketlab-dev/validation/docs-scratch/p4-summaries"
    run = "a" * 32
    leaf = tmp_path / base / run
    leaf.mkdir(parents=True, mode=0o755)
    leaf.parent.chmod(0o700)
    leaf.chmod(0o700)

    with absolute_dir(tmp_path) as root_fd:
        with references.consumer_read_leases(root_fd, [(base, run)]) as leased:
            assert (base, run) in leased


def test_bounded_measurement_covers_a_standard_report_tree(tmp_path):
    from dev_storage_fs import absolute_dir, measure

    root = tmp_path / "managed-report-tree"
    root.mkdir(mode=0o700)
    for index in range(1100):
        (root / f"{index:04d}.json").write_text("{}", encoding="ascii")

    with absolute_dir(root.parent) as parent:
        observed = measure(parent, root.name)

    assert observed["complete"] is True
    assert observed["entries"] == 1101


def test_reconciliation_preserves_historical_block_and_current_projection():
    catalog = cases.load_catalog()
    ledger = p.load_json(p.CONTRACT / "p4-source-reconciliation.json")
    historical = ledger["historical_top_level_state_before_increment_22"]
    assert historical["qualification_status"] == (
        "C2 STANDARD HISTORICAL BASELINE CLOSED; C3 STANDARD CLOSED AT ORIGINAL "
        "EXECUTABLE SOURCE; STAGE 2A AUTHORED — NOT EXECUTED; ENHANCED "
        "DEFERRED — FAIL-CLOSED"
    )
    assert historical["disposition"] == (
        "P4 STAGE 2A — PARTIAL SOURCE IMPLEMENTATION — C4–C6 BOUNDED CHECKPOINT; "
        "CODEX COMPLETION REQUIRED"
    )
    assert ledger["qualification_status"] == (
        "C1–C6 PRESERVED; C7–C8 CURRENT-SOURCE STANDARD DEVELOPMENT QUALIFIED AT "
        "75113ace2a273516a4502db3baac544eb652ee49; ENHANCED DEFERRED — "
        "UNQUALIFIED — FAIL-CLOSED"
    )
    assert ledger["disposition"] == (
        "P4 C7–C8 CURRENT-SOURCE STANDARD DEVELOPMENT PROFILE CLOSED; ENHANCED "
        "DEFERRED — FAIL-CLOSED; REQUIRED CI PASSED"
    )
    assert all(scope["source_coverage"] == "partial" for scope in catalog["scopes"])
    assert {case["scenario_id"] for case in catalog["cases"]} == set(cases.GROUPS)


def test_real_fixture_binding_rejects_description_only():
    case = next(row for row in cases.load_catalog()["cases"] if row["case_id"] == "Q4-001")
    binding = {"producer_id": real.LANES["docs"], "artifact_class": "deterministic-completion-summary",
               "profile_id": "p4-small-completion-summary/v1", "workspace": "a" * 64}
    row = {"schema_version": cases.CASE_V1, "fixture_digest": p.digest(case["fixture"])}
    with pytest.raises(p.PolicyError, match="P4_CASE_REAL_FIXTURE_REQUIRED"):
        cases.verify_fixture(row, case, binding)


def test_real_fixture_binding_checks_exact_artifact_scope():
    case = next(row for row in cases.load_catalog()["cases"] if row["case_id"] == "Q4-001")
    binding = {"producer_id": real.LANES["docs"], "artifact_class": "deterministic-completion-summary",
               "profile_id": "p4-small-completion-summary/v1", "workspace": "a" * 64}
    fixture = {"producer": real.LANES["docs"], "workspace": binding["workspace"], "source_head": "b" * 40,
               "artifacts": [{"artifact_class": artifact, "profile_id": profile, "run_id": "c" * 32,
                              "allocation_identity": str(index) * 64}
                             for index, (_, _, artifact, profile) in enumerate(real.namespaces_for("docs"))]}
    fixture["preservation"] = {"before": [], "after_digest": p.digest([])}
    row = {"schema_version": cases.CASE_V5, "fixture_digest": p.digest(fixture),
           "source_head": fixture["source_head"], "fixture_observation": fixture}
    cases.verify_fixture(row, case, binding)
    fixture["artifacts"].pop()
    row["fixture_digest"] = p.digest(fixture)
    with pytest.raises(p.PolicyError, match="P4_CASE_REAL_FIXTURE_CHANGED"):
        cases.verify_fixture(row, case, binding)


def test_historical_binding_uses_original_policy_and_registry(monkeypatch):
    policy, registry = {"mode": "historical"}, {"version": "historical"}
    monkeypatch.setattr(cases, "historical_contract", lambda root, body, name:
                        {"policy.json": policy, "producer-registry.json": registry}[name])
    profile = {"profile_id": "p4-small-completion-summary/v1", "profile_digest": "d" * 64}
    binding = {**profile, "policy_digest": p.digest(policy), "registry_digest": p.digest(registry)}
    evidence = {"body": {"binding": binding}}
    plan = {"policy_digest": p.digest({"policy": policy, "registry": registry}),
            "registry_digest": p.digest(registry), "details": {"profile": profile}}
    cases.historical_plan_binding(p.ROOT, evidence, plan)
    plan["registry_digest"] = "0" * 64
    with pytest.raises(p.PolicyError, match="P4_RECOVERY_HISTORICAL_BINDING_CHANGED"):
        cases.historical_plan_binding(p.ROOT, evidence, plan)


def test_actual_cache_observation_lanes_have_distinct_fixed_producers():
    import dev_storage_profiles as profiles
    for lane in ("cache-github", "cache-pypi"):
        assert real.LANES[lane] == "developer-tool-cache"
        assert [(artifact, profile) for _, _, artifact, profile in real.namespaces_for(lane)] == [
            (profiles.CACHE_CLASS, profiles.CACHE)]


def test_run_quiescence_path_boundary_and_fail_closed(tmp_path, monkeypatch):
    import dev_storage_run_quiescence as q
    assert q.references(str(tmp_path / "run" / "file"), tmp_path / "run")
    assert q.references(str(tmp_path / "run" / "file") + " (deleted)", tmp_path / "run")
    assert not q.references(str(tmp_path / "run2"), tmp_path / "run")
    def uncertain(*args):
        raise PermissionError()
    monkeypatch.setattr(q, "scan", uncertain)
    assert q.guarded(tmp_path, "a" * 24) is None


def test_actual_observer_rejects_mutation_of_preexisting_registered_payload(monkeypatch, tmp_path):
    lane = "validation"
    base = real.namespaces_for(lane)[0][0]
    old = "a" * 32
    initial = [{"namespace": base, "run_id": old, "root_identity": "b" * 64, "digest": "c" * 64}]
    monkeypatch.setattr(real.p, "ROOT", tmp_path)
    monkeypatch.setattr(real.sys, "platform", "linux")
    monkeypatch.delenv("TERMUX_VERSION", raising=False)
    # Exercise the independent after observer on an explicitly isolated root.
    root = tmp_path / "pocketlab-p4-qualification-test"
    root.mkdir(mode=0o700)
    monkeypatch.setattr(real.p, "ROOT", root)
    monkeypatch.setenv("POCKETLAB_P4_REAL_CASE", lane)
    monkeypatch.setenv("POCKETLAB_P4_EXPECTED_HEAD", "d" * 40)
    monkeypatch.setenv("POCKETLAB_P4_OBSERVER_BASELINE", p.canonical({
        "runs": {base: [old]}, "preserved": initial}).decode())
    monkeypatch.setattr(real, "observe_delta", lambda *args: {"artifacts": []})
    monkeypatch.setattr(real, "preserved_artifacts", lambda *args: initial)
    observed = real.observer(root, lane, "--observe-after")
    assert observed["preservation"] == {"before": initial, "after_digest": p.digest(initial)}
    monkeypatch.setattr(real, "preserved_artifacts", lambda *args: [{**initial[0], "digest": "e" * 64}])
    with pytest.raises(p.PolicyError, match="P4_REAL_CASE_PROTECTED_ARTIFACT_CHANGED"):
        real.observer(root, lane, "--observe-after")


def test_preserved_rows_are_canonicalized_before_lifecycle_binding():
    source = (ROOT / "scripts/dev/lite/dev_storage_real_case.py").read_text(encoding="utf-8")
    function = source[source.index("def preserved_artifacts"):source.index("def observe_delta")]
    assert "return sorted(rows, key=p.canonical)" in function


def test_case_evidence_accepts_the_observer_canonical_preservation_order():
    source = (ROOT / "scripts/dev/lite/dev_storage_case_evidence.py").read_text(encoding="utf-8")
    assert "prior != sorted(prior, key=p.canonical)" in source


def test_signer_preservation_readback_avoids_durable_lease_mutation():
    source = (ROOT / "scripts/dev/lite/dev_storage_case_runner.py").read_text(encoding="utf-8")
    assert "preserved_artifacts(root, lane, runs, consumer_id=None)" in source
