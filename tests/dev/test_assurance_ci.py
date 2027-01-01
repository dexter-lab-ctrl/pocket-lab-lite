"""Synthetic authenticated provider and inert in-memory artifacts for the public M10 route."""
import base64
from io import BytesIO
from pathlib import Path
import sys
import zipfile

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/dev/lite"))
import assurance_ci as ci
import assurance_readiness as m10
from assurance_source import canonical, digest

NOW = "2026-12-31T00:00:00Z"
SOURCE = dict(candidate_commit="a"*40, candidate_tree="b"*40, base_commit="c"*40,
              base_tree="d"*40, checkout="MATCH", workspace_state="CLEAN", shallow=False, untracked=False)


def provider(name, event, *, attempt=1):
    repo = dict(full_name=ci.REPO, id=123)
    pr = event == "pull_request"
    head, tree, base = SOURCE["candidate_commit"], SOURCE["candidate_tree"], SOURCE["base_commit"]
    merge, merge_tree = "e"*40, "f"*40
    revision = merge if pr else head
    integration = pr and name != ci.JOBS[0]
    run = dict(id=685001, repository=repo, head_repository=repo, workflow_id=99, name=ci.JOB_NAME,
               event=event, path=ci.CI, head_sha=head, head_branch="topic" if pr else "main",
               run_attempt=attempt, updated_at=NOW, status="completed", conclusion="success")
    if pr:
        run["pull_requests"] = [dict(number=1, head=dict(sha=head, repo=repo),
                                    base=dict(sha=base, repo=repo, ref="main"))]
    raw = (ROOT / ci.CI).read_bytes()
    spec = yaml.safe_load(raw)["jobs"][name]["steps"]
    steps = [dict(status="completed", conclusion="success", started_at=NOW, completed_at=NOW,
                  name=s["name"] if s.get("id") != "lane_upload" else ci.UPLOAD)
             for s in spec if "name" in s]
    steps[-1]["name"] = "Record lane artifact 505"
    job = dict(id=901, run_id=run["id"], run_attempt=attempt, head_sha=head, name=name,
               status="completed", conclusion="success", started_at=NOW, completed_at=NOW, steps=steps)
    obs = dict(clean=True, candidate=head, tree=tree, checkout=merge if integration else head,
               checkout_tree=merge_tree if integration else tree, ref_digest=digest(
                   b"HEAD" if pr or name == ci.JOBS[0] else b"main"),
               repository=ci.REPO, event=event, job=name, run=str(run["id"]), attempt=attempt,
               base=base if pr else None, definition=ci.definitions(ROOT),
               revision=revision, workflow=digest(raw), event_sha=revision)
    bundle = dict(schema_version="assurance-quality/v1", source=obs, started=NOW, ended=NOW,
                  stable=True, pending=0, records=[], execution_authorization=False)
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr(ci.BUNDLE, canonical(bundle))
    blob = buf.getvalue()
    artifact = dict(name=f"lite-lanes-{name}-685001-{attempt}", id=505, created_at=NOW,
                    expires_at="2027-01-10T00:00:00Z", expired=False, digest="sha256:"+digest(blob),
                    size_in_bytes=len(blob), workflow_run=dict(id=685001, head_sha=head,
                    repository_id=123, head_repository_id=123))
    url = ci.API + "actions/runs/685001"
    data = {url: run, url+"/jobs?filter=all&per_page=100": dict(total_count=1, jobs=[job]),
            url+"/artifacts?per_page=100": dict(total_count=1, artifacts=[artifact]),
            ci.API+"actions/artifacts/505/zip": blob,
            ci.API+"git/commits/"+head: dict(sha=head, tree=dict(sha=tree)),
            ci.API+"git/commits/"+merge: dict(sha=merge, tree=dict(sha=merge_tree),
                                             parents=[dict(sha=base), dict(sha=head)]),
            ci.API+"contents/"+ci.CI+"?ref="+revision: dict(path=ci.CI, encoding="base64",
                                                        content=base64.b64encode(raw).decode())}
    return data, run, job, artifact


def collect(monkeypatch, data, job):
    monkeypatch.setattr(m10, "_github_repository", lambda root: ci.REPO)
    monkeypatch.setattr(m10, "_github_api", lambda root, endpoint: data[endpoint])
    return m10._collect_ci(ROOT, "main", SOURCE, "qualification", NOW, "685001", [job["name"]])


@pytest.mark.parametrize("event", ["push", "pull_request"])
@pytest.mark.parametrize("name", ci.JOBS)
def test_observed_checkout_class_never_fans_out(monkeypatch, name, event):
    data, _, job, _ = provider(name, event)
    observed, record = collect(monkeypatch, data, job)
    merge = event == "pull_request" and name != ci.JOBS[0]
    assert record["jobs"][0]["checkout"] == ("PR_INTEGRATION" if merge else "EXACT_CANDIDATE")
    assert observed["ci"]["ci:"+name]["status"] == ("INCOMPATIBLE" if merge else "VERIFIED")
    assert observed["receipts"] == {}


@pytest.mark.parametrize("fault", ["digest", "expired", "job", "copied", "branch", "workflow", "tree",
                                   "event", "origin", "attempt", "marker", "definition", "manual"])
def test_incomplete_issuer_cannot_qualify(monkeypatch, fault):
    data, run, job, asset = provider(ci.JOBS[1], "push")
    if fault == "digest":
        asset["digest"] = "sha256:" + "0"*64
    elif fault == "expired":
        asset["expired"] = True
    elif fault == "copied":
        asset["workflow_run"]["id"] += 1
    elif fault == "job":
        job["run_id"] += 1
    elif fault == "branch":
        run["head_branch"] = "topic"
    elif fault == "workflow":
        run["path"] = "other"
    elif fault == "tree":
        data[ci.API+"git/commits/"+run["head_sha"]]["tree"]["sha"] = "9"*40
    elif fault == "origin":
        run["repository"]["full_name"] = "other/repo"
    elif fault == "attempt":
        job["run_attempt"] = 2
    elif fault == "marker":
        job["steps"].pop()
    elif fault == "definition":
        data[ci.API+"contents/"+ci.CI+"?ref="+run["head_sha"]]["content"] = ""
    elif fault == "manual":
        data[ci.API+"actions/artifacts/505/zip"] = b'{"status":"PASS"}'
    else:
        run["event"] = "workflow_dispatch"
    try:
        observed, _ = collect(monkeypatch, data, job)
    except (KeyError, ValueError):
        return
    assert observed["ci"]["ci:"+job["name"]]["status"] != "VERIFIED"


def test_parents_and_retry_history(monkeypatch):
    data, _, job, _ = provider(ci.JOBS[0], "pull_request")
    data[ci.API+"git/commits/"+"e"*40]["parents"].reverse()
    assert collect(monkeypatch, data, job)[1]["jobs"][0]["disposition"] == "INCOMPATIBLE"
    data, _, job, _ = provider(ci.JOBS[0], "push", attempt=2)
    assert collect(monkeypatch, data, job)[1]["jobs"][0]["disposition"] == "INCOMPATIBLE"
    page = data[ci.API+"actions/runs/685001/jobs?filter=all&per_page=100"]
    page["jobs"].append(dict(job, id=900, run_attempt=1, conclusion="failure"))
    page["total_count"] += 1
    receipt = collect(monkeypatch, data, job)[0]["ci"]["ci:"+job["name"]]
    assert receipt["status"] == "VERIFIED" and receipt["attempt_history"] == ["FAILED"]


def test_unknown_previous_job_is_never_a_verified_retry(monkeypatch):
    data, _, job, _ = provider(ci.JOBS[1], "push", attempt=2)
    page = data[ci.API+"actions/runs/685001/jobs?filter=all&per_page=100"]
    page["jobs"].append(dict(job, id=900, run_attempt=1, conclusion=None))
    page["total_count"] += 1
    receipt = collect(monkeypatch, data, job)[0]["ci"]["ci:"+job["name"]]
    assert receipt["status"] == "INCOMPATIBLE" and receipt["attempt_history"] == ["UNKNOWN"]


@pytest.mark.parametrize("event,copy", [("push", False), ("pull_request", False), ("push", True)])
def test_task_member_requires_the_same_issuer_and_checkout(monkeypatch, event, copy):
    import assurance_receipts as lanes
    from test_assurance_receipts import synthetic
    data, run, job, asset = provider(ci.JOBS[1], event)
    resource = ci.API + "actions/artifacts/505/zip"
    payload = ci.unpack(data[resource], asset["digest"])
    source = payload["source"]
    start, result, member = synthetic()
    start.update({k: source[k] for k in ("checkout", "checkout_tree", "candidate", "tree",
                                         "base", "definition", "ref_digest")})
    start["class"] = "EXACT_CANDIDATE" if event == "push" else "PR_INTEGRATION"
    start.update(lane="diagnostics", task=lanes.route("diagnostics")[0].task, started=NOW,
                 provider={k: source[k] for k in ("run", "event", "job", "attempt", "workflow", "revision")})
    if copy:
        start["provider"]["run"] = str(run["id"] + 1)
    result.update(start_digest=digest(start), ended=NOW)
    payload["records"] = [dict(receipt=lanes.seal(start, result), member=member)]
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr(ci.BUNDLE, canonical(payload))
    data[resource] = stream.getvalue()
    asset.update(size_in_bytes=len(data[resource]), digest="sha256:" + digest(data[resource]))
    evidence, record = collect(monkeypatch, data, job)
    if copy:
        assert record["jobs"][0]["checkout"] == "UNKNOWN" and evidence["receipts"] == {}
    elif event == "push":
        assert list(evidence["receipts"]) == ["lane:diagnostics"]
        assert evidence["receipts"]["lane:diagnostics"]["hosted"] is True
    else:
        assert record["jobs"][0]["lane_results"] == {"diagnostics": "VERIFIED"}
        assert evidence["receipts"] == {}
