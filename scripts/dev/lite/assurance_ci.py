"""Authenticated quality observations. Only explicit M10 CI selection calls GitHub."""
from __future__ import annotations

import base64
from io import BytesIO
import os
import re
import stat
import subprocess
import threading
import zipfile
import zlib

import yaml

from assurance_catalog import CI
from assurance_hosted import START, END, UPLOAD, JOBS, MAX_ARCHIVE, BUNDLE
from assurance_receipts import REPO, require, stamp, verify, definitions
from assurance_source import SHA, canonical, decode, digest, read, ERRORS

API = "repos/" + REPO + "/"
JOB_NAME = "Pocket Lab Lite quality"
REMOTE = re.compile(r"(?:actions/runs/[1-9][0-9]{0,19}(?:/jobs\?filter=all&per_page=100|/artifacts\?per_page=100)?"
                    r"|actions/artifacts/[1-9][0-9]{0,19}/zip|git/commits/[a-f0-9]{40}"
                    r"|contents/\.github/workflows/lite-quality\.yml\?ref=[a-f0-9]{40})")
ARCHIVE_ERRORS = ERRORS + (zipfile.BadZipFile, EOFError, zlib.error, NotImplementedError, yaml.YAMLError)


def api(root, endpoint):
    if not endpoint.startswith(API) or not REMOTE.fullmatch(endpoint[len(API):]):
        raise ValueError("CI_API_MALFORMED")
    archive = endpoint.endswith("/zip")
    limit = MAX_ARCHIVE if archive else 2_000_000
    env = dict(os.environ, GH_PROMPT_DISABLED="1", GH_PAGER="cat", GH_HOST="github.com",
               GIT_TERMINAL_PROMPT="0")
    argv = ["gh", "api", "--hostname", "github.com", "--method", "GET", endpoint]
    with subprocess.Popen(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        data = []
        def bounded():
            data.append(child.stdout.read(limit + 1))
        reader = threading.Thread(target=bounded, daemon=True)
        reader.start()
        try:
            reader.join(12)
            if (reader.is_alive() or not data or not 0 < len(data[0]) <= limit
                    or child.wait(timeout=1) != 0):
                raise ValueError("CI_LOOKUP_UNAVAILABLE")
        finally:
            if child.poll() is None:
                child.kill()
    if archive:
        return data[0]
    from assurance_inputs import parse_json
    return parse_json(data[0])


def positive(number):
    return type(number) is int and 0 < number < 10**20


def unique(rows):
    require(len(rows) == 1)
    return rows[0]


def successful(step):
    return step["status"] == "completed" and step["conclusion"] == "success"


def verify_run(root, source, run_id, run, fetch):
    if not (positive(run["id"]) and str(run["id"]) == run_id
            and run["repository"]["full_name"] == REPO and run["head_repository"]["full_name"] == REPO):
        raise ValueError("CI_REPOSITORY_MISMATCH")
    if run["name"] != JOB_NAME or run["path"] != CI or not positive(run["workflow_id"]):
        raise ValueError("CI_WORKFLOW_MISMATCH")
    require(positive(run["run_attempt"]) and run["run_attempt"] <= 32)
    require(run["head_sha"] == source["candidate_commit"] and SHA.fullmatch(run["head_sha"]))
    if run["event"] == "pull_request":
        pr = unique(run["pull_requests"])
        require(positive(pr["number"]) and pr["head"]["sha"] == run["head_sha"]
                and pr["base"]["ref"] == "main" and pr["base"]["sha"] == source["base_commit"]
                and pr["head"]["repo"]["id"] == pr["base"]["repo"]["id"] == run["repository"]["id"])
        number = pr["number"]
    elif run["event"] == "push" and run["head_branch"] == "main":
        number = None
    else:
        raise ValueError("CI_RUN_BINDING_INVALID")
    commit = fetch(root, API + "git/commits/" + run["head_sha"])
    require(commit["sha"] == run["head_sha"] and commit["tree"]["sha"] == source["candidate_tree"])
    return number


def index_jobs(run, page):
    jobs = page["jobs"]
    require(isinstance(jobs, list) and page["total_count"] == len(jobs) <= 100)
    result, seen = {}, set()
    for job in jobs:
        key = (job["name"], job["run_attempt"])
        require(job["run_id"] == run["id"] and job["head_sha"] == run["head_sha"]
                and positive(job["id"]) and job["id"] not in seen and key not in result
                and positive(key[1]) and key[1] <= run["run_attempt"] and key[0] in JOBS)
        seen.add(job["id"])
        result[key] = job
    return result


def unpack(raw, expected):
    require(len(raw) <= MAX_ARCHIVE and expected == "sha256:" + digest(raw))
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        entry = unique(archive.infolist())
        require(entry.orig_filename == BUNDLE and not entry.flag_bits & 1
                and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                and stat.S_IFMT(entry.external_attr >> 16) in (0, stat.S_IFREG)
                and 0 < entry.file_size <= MAX_ARCHIVE // 2)
        with archive.open(entry) as stream:
            payload = stream.read(MAX_ARCHIVE // 2 + 1)
        obj = decode(payload)
        require(len(payload) == entry.file_size and payload == canonical(obj))
        return obj


def artifact_for(root, run, job, page, as_of, fetch):
    name = f"lite-lanes-{job['name']}-{run['id']}-{run['run_attempt']}"
    require(page["total_count"] == len(page["artifacts"]) <= 100)
    artifact = unique([a for a in page["artifacts"] if a["name"] == name])
    link = artifact["workflow_run"]
    require(positive(artifact["id"]) and link["id"] == run["id"]
            and link["repository_id"] == link["head_repository_id"] == run["repository"]["id"]
            and link["head_sha"] == run["head_sha"] and artifact["expired"] is False
            and stamp(job["started_at"]) <= stamp(artifact["created_at"]) <= stamp(job["completed_at"])
            <= stamp(as_of) < stamp(artifact["expires_at"]))
    marker = "Record lane artifact " + str(artifact["id"])
    steps = job["steps"]
    require(isinstance(steps, list) and 4 <= len(steps) <= 100)
    require(successful(unique([step for step in steps if step["name"] == marker])))
    require(positive(artifact["size_in_bytes"]) and artifact["size_in_bytes"] <= MAX_ARCHIVE)
    raw = fetch(root, API + "actions/artifacts/" + str(artifact["id"]) + "/zip")
    require(len(raw) == artifact["size_in_bytes"])
    return unpack(raw, artifact["digest"]), artifact


def checkout_class(root, run, source, job, bundle, definition, fetch):
    require(set(bundle) == {"schema_version", "source", "started", "ended", "stable", "records",
                            "pending", "execution_authorization"}
            and bundle["schema_version"] == "assurance-quality/v1"
            and bundle["execution_authorization"] is False and bundle["stable"] is True
            and type(bundle["pending"]) is int and 0 <= bundle["pending"] <= 96
            and stamp(job["started_at"]) <= stamp(bundle["started"]) <= stamp(bundle["ended"])
            <= stamp(job["completed_at"]))
    obs = bundle["source"]
    require(set(obs) == {"repository", "run", "attempt", "job", "event", "workflow", "revision",
                         "candidate", "tree", "checkout", "checkout_tree", "ref_digest",
                         "base", "event_sha", "definition", "clean"})
    pr = run["event"] == "pull_request"
    revision = obs["revision"]
    expected = read(root, CI)
    require(obs["clean"] is True and obs["repository"] == REPO and obs["job"] == job["name"]
            and obs["run"] == str(run["id"]) and type(obs["attempt"]) is int
            and obs["attempt"] == run["run_attempt"] and obs["event"] == run["event"]
            and obs["workflow"] == digest(expected) and obs["definition"] == definition
            and obs["candidate"] == source["candidate_commit"] and obs["tree"] == source["candidate_tree"]
            and obs["base"] == (source["base_commit"] if pr else None)
            and SHA.fullmatch(revision) and obs["event_sha"] == revision)
    workflow = fetch(root, API + "contents/" + CI + "?ref=" + revision)
    require(workflow["path"] == CI and workflow["encoding"] == "base64"
            and base64.b64decode(workflow["content"].replace("\n", ""), validate=True) == expected)
    spec = yaml.safe_load(expected)["jobs"][job["name"]]["steps"]
    checkout = unique([s for s in spec if s.get("uses", "").startswith("actions/checkout@")])
    ref = checkout.get("with", {}).get("ref")
    if job["name"] == JOBS[0]:
        require(ref == "$" + "{{ env.CANDIDATE_SHA }}")
    else:
        require(ref is None)
    if pr:
        merge = fetch(root, API + "git/commits/" + revision)
        require(merge["sha"] == revision and [p["sha"] for p in merge["parents"]]
                == [source["base_commit"], source["candidate_commit"]])
        if ref is None:
            require(obs["checkout"] == revision and obs["checkout_tree"] == merge["tree"]["sha"]
                    and obs["ref_digest"] == digest(b"HEAD"))
            return "PR_INTEGRATION"
    else:
        require(revision == source["candidate_commit"])
    require(obs["checkout"] == source["candidate_commit"] and obs["checkout_tree"] == source["candidate_tree"]
            and obs["ref_digest"] == digest(b"HEAD" if ref else b"main"))
    return "EXACT_CANDIDATE"


def verify_steps(root, job, required):
    spec = yaml.safe_load(read(root, CI))["jobs"][job["name"]]["steps"]
    markers = {s["name"] for s in spec if "name" in s and "if" not in s} | {START, END, UPLOAD, *required}
    steps = job["steps"]
    require(all(successful(unique([step for step in steps if step["name"] == name])) for name in markers))
    require(all(successful(s) for s in steps if not s["name"].startswith(("Post ", "Complete job"))))
    return {line.split()[1]: step["name"] for step in spec if "run" in step
            for line in step["run"].splitlines() if line.startswith("task lite:")}


def verified_records(root, job, bundle, role, tasks, as_of):
    source = bundle["source"]
    rows = bundle["records"]
    require(isinstance(rows, list) and len(rows) <= 32)
    verified = {}
    for record in rows:
        require(set(record) == {"receipt", "member"})
        receipt = record["receipt"]
        start = receipt["start"]
        verify(root, receipt, start, receipt["result"], record["member"], as_of=as_of,
               definition=source["definition"])
        require(start["class"] == role and start["provider"] == {k: source[k] for k in
                ("job", "run", "attempt", "event", "workflow", "revision")})
        require(all(start[k] == source[k] for k in ("checkout", "checkout_tree", "tree", "candidate",
                                                   "base", "ref_digest")))
        require(start["lane"] not in verified and start["task"] in tasks)
        step = unique([s for s in job["steps"] if s["name"] == tasks[start["task"]]])
        require(successful(step) and stamp(step["started_at"]) <= stamp(start["started"])
                <= stamp(receipt["result"]["ended"]) <= stamp(step["completed_at"]))
        verified[start["lane"]] = receipt
    return verified
