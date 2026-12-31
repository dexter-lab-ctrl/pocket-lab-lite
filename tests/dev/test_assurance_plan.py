"""Planning fixtures use local temporary Git objects. No selected task is run."""
import copy
from io import BytesIO
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_plan as app
from assurance_source import canonical, digest, resolve, workspace


@pytest.fixture(scope="module")
def model():
    return app.inputs(ROOT)


def choose(model, *paths, intent="development"):
    rows, rules, _, _, issues = model
    assert not issues
    selected, surfaces = app.select(rows, rules, [("M", [p], "x") for p in paths], intent, set())
    return {r["id"]: r for r in selected if r["disposition"] != "not-applicable"}


@pytest.mark.parametrize("path,required", [
    ("tests/backend/test_lite_fleet_multi_role_invites_governance.py", "product-review remote-review"),
    ("contracts/assurance/checkpoints.schema.json", "product-review remote-review"),
    ("src/lite/Button.jsx", "frontend stories mocked accessibility visual"),
    ("src/theme/tokens.css", "full security"),
    ("pocket-lab-final-structure/runtime/api_fastapi/routers/apps.py", "backend api consumer parity mocked openapi"),
    ("pocket-lab-final-structure/runtime/workers/pocketlab_worker.py", "events isolated backend"),
    ("contracts/events.json", "events contracts isolated"),
    ("runtime/db/schema/0003.sql", "migration parity isolated full"),
    ("security/policy.rego", "trust negative security full"),
    ("docs/validation/index.md", "docs docs-browser"),
    ("scripts/docs/graphviz/render.py", "docs sync docs-browser full"),
    ("scripts/dev/lite/dev_storage_admission.py", "storage admission controller"),
    ("package-lock.json", "full isolated registry"),
    (".github/workflows/new.yml", "package full negative"),
    ("totally/unknown", "full isolated security"),
])
def test_surfaces(model, path, required):
    assert set(required.split()) <= set(choose(model, path))


def test_union_and_gate_order(model):
    a, b = "src/ux.ts", "runtime/worker.py"
    selected = choose(model, a, b, a, intent="qualification")
    assert selected == choose(model, b, a, intent="qualification")
    for key, value in selected.items():
        for dep in value["dependencies"]:
            assert list(selected).index(dep) < list(selected).index(key)
    assert all(selected[k]["required"] for k in ("isolated", "full", "registry"))
    assert choose(model, intent="release")["release"]["required"]
    assert choose(model, intent="release")["release"]["disposition"] == "deferred"
    assert "admission" not in choose(model, "scripts/dev/lite/dev_storage_inventory.py")


@pytest.fixture
def local(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                                        *args], cwd=tmp_path)
    git("init", "-q")
    (tmp_path / "old").write_text("rename")
    (tmp_path / "deleted").write_text("obsolete")
    git("add", ".")
    git("commit", "-qm", "before")
    git("mv", "old", "new")
    git("rm", "deleted")
    (tmp_path / "added").write_text("different")
    git("add", ".")
    git("commit", "-qm", "after")
    return tmp_path


def test_local_only_and_no_writes(local):
    index = local / ".git/index"
    before = index.read_bytes()
    state = workspace(local, "HEAD", "HEAD~1")
    assert state["workspace_state"] == "CLEAN"
    rows, issues = app.changes(local, state)
    assert {r[0] for r in rows} == {"R", "A", "D"}
    assert ("R", ["old", "new"]) in [r[:2] for r in rows]
    assert "POSSIBLE_RENAME" in issues
    assert not app.changes(local, workspace(local, "HEAD", "HEAD"))[0]
    assert app.changes(local, workspace(local, "HEAD", "absent"))[1] == ["REF_UNAVAILABLE"]
    (local / "untracked").write_text("local")
    assert workspace(local)["untracked"]
    assert index.read_bytes() == before
    for ref in ("--help", "../path", "HEAD:secret", "https://example.invalid"):
        with pytest.raises(ValueError):
            resolve(local, ref)


def test_digest_and_check(local, model, monkeypatch):
    original = app.schema
    monkeypatch.setattr(app, "schema", lambda root, key, obj: original(ROOT, key, obj))
    monkeypatch.setattr(app, "inputs", lambda root: (*model[:4], set()))
    args = (local, "HEAD~1", "HEAD", "release")
    proposal = app.build(*args)
    assert app.build(*args) == proposal
    assert app.build(*args[:3], "development")["plan_id"] != proposal["plan_id"]
    assert "deleted" not in canonical(proposal).decode()
    assert app.check(local, app.incoming(BytesIO(canonical(proposal))), *args[1:]) == proposal
    for patch in (lambda p: p["lanes"].pop(), lambda p: p["lanes"].append(p["lanes"][0]),
                  lambda p: p["lanes"][0].update(route="../bad"),
                  lambda p: p["lanes"][0].update(dependencies=["broken"]),
                  lambda p: p.update(execution_authorization=True), lambda p: p.update(injected=True)):
        edited = copy.deepcopy(proposal)
        patch(edited)
        edited.pop("plan_id")
        edited["plan_id"] = digest(edited)
        with pytest.raises(ValueError):
            app.check(local, edited, *args[1:])
    (local / "added").write_text("changed")
    with pytest.raises(ValueError):
        app.check(local, proposal, *args[1:])


def test_diff_limits_and_gaps(monkeypatch):
    raw = (":160000 160000 " + "0"*40 + " " + "1"*40 + " M\0module\0").encode()
    assert app.parse(raw)[1] == ["SUBMODULE"]
    assert "UNSUPPORTED_PATH" in app.parse(raw.replace(b"module", b"unsafe\nname"))[1]
    assert app.parse(raw * (app.MAX_CHANGES + 1))[1] == ["DIFF_LIMIT"]
    with pytest.raises(ValueError):
        app.parse(raw[:-1])
    monkeypatch.setattr(app, "workspace", lambda *a: dict(checkout="MISMATCH", shallow=True,
                        untracked=True, workspace_state="DIRTY", ignored=True, base_commit=None))
    result = app.build(ROOT, "missing", "HEAD", "qualification")
    assert {"HISTORY_INCOMPLETE", "MODEL_CHECKOUT_MISMATCH", "UNTRACKED", "REF_UNAVAILABLE"} <= set(result["uncertainties"])
    assert result["fallback"] and not result["execution_authorization"]


def test_missing_advisor_retains_mandatory_gates(monkeypatch):
    monkeypatch.setitem(sys.modules, "change_advisor", None)
    rows, rules, _, _, issues = app.inputs(ROOT)
    assert not rules and "ROUTE_OR_GRAPH_GAP" in issues
    result, _ = app.select(rows, rules, [("M", ["src/leaf.ts"], "x")], "qualification", issues)
    assert {"full", "isolated", "registry", "assurance"} <= {r["id"] for r in result if r["required"]}


@pytest.mark.parametrize("path", [
    "scripts/dev/lite/assurance_experiments.py", "runtime/workers/worker.py",
    "contracts/operation-event.json", "scripts/dev/lite/qualification_webdav.py"])
def test_bc_dependency_closure_preserves_required_jobs(model, path):
    rows = choose(model, path, intent="qualification")
    assert set(("assurance", "diagnostics", "invariants", "resilience")) <= rows.keys()
    assert rows["isolated"]["required"] and rows["registry"]["required"]
    assert rows["isolated"]["disposition"] == "deferred"


def test_security_and_edge_impact_only(model):
    for path in ("security/assurance/tools.yaml", "scripts/dev/lite/assurance_security.py", "unknown/new"):
        assert "security-review" in choose(model, path)
    for path in ("src/performance/test.js", "runtime/worker.py", "scripts/dev/lite/run-android.sh"):
        assert "edge-review" in choose(model, path)
    rows = choose(model, "src/performance/edge.js", intent="qualification")
    assert rows["edge-review"]["required"] and rows["security-review"]["required"]
    assert rows["android-browser"]["disposition"] == "deferred"
    assert not rows["android-browser"]["required"]
