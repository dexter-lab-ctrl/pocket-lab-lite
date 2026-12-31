"""Bounded checkout observations for the three existing Lite quality jobs.

Uses only stdlib before tool setup and in the Node job. Provider verification
belongs to the authenticated reader, never to this self-report.
"""
from __future__ import annotations

import os
from pathlib import Path
import sys

from assurance_catalog import CI, ROOT
import assurance_receipts as lanes
from assurance_run import checkout, corroborate
from assurance_source import canonical, decode, digest, ERRORS, read, resolve

JOBS = ("isolated-devpc-qualification", "quick-and-docs", "ui-performance-qualification")
START = "Observe actual quality checkout"
END = "Finalize lane evidence"
UPLOAD = "Upload bounded lane evidence"
MAX_ARCHIVE = 262144
BUNDLE = "quality.json"


def observe(root, env):
    actual = checkout(root)
    pr = env["GITHUB_EVENT_NAME"] == "pull_request"
    commit, tree = resolve(root, env["LANE_HEAD"] if pr else "HEAD")
    lanes.require(env["GITHUB_JOB"] in JOBS and env["GITHUB_REPOSITORY"] == lanes.REPO)
    return dict(actual, repository=lanes.REPO, job=env["GITHUB_JOB"], event=env["GITHUB_EVENT_NAME"],
                run=env["GITHUB_RUN_ID"], attempt=int(env["GITHUB_RUN_ATTEMPT"]),
                workflow=digest(read(root, CI)), revision=env["GITHUB_WORKFLOW_SHA"],
                candidate=commit, tree=tree, base=env["LANE_BASE"] if pr else None,
                event_sha=env["GITHUB_SHA"], definition=lanes.definitions(root))


def collect(root, start):
    if start["job"] == JOBS[2]:
        return [], 0
    result, pending = [], 0
    try:
        with lanes.bucket(root, start["checkout"]) as fd:
            keys = lanes.keys(fd)
    except FileNotFoundError:
        return [], 0
    for key in keys:
        try:
            receipt, member = lanes.original(root, start["checkout"], key,
                                             lanes.utc(), start["definition"])
            corroborate(root, receipt["start"], member)
            result.append({"receipt": receipt, "member": member})
        except ERRORS:
            pending += 1
    return result, pending


def write(directory, filename, value):
    raw = canonical(value)
    lanes.require(len(raw) <= MAX_ARCHIVE // 2)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    parent = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        lanes.require(os.fstat(parent).st_uid == os.geteuid() and not os.fstat(parent).st_mode & 0o077)
        with os.fdopen(os.open(filename, flags, 0o600, dir_fd=parent), "wb") as stream:
            stream.write(raw)
    finally:
        os.close(parent)


def main(phase):
    directory = Path(os.environ["RUNNER_TEMP"]) / "pocketlab-quality"
    now = observe(ROOT, os.environ)
    if phase == "start":
        directory.mkdir(mode=0o700)
        write(directory, "checkout.json", dict(now, started=lanes.utc()))
        return
    lanes.require(phase == "finish" and not directory.is_symlink())
    start = decode(read(directory, "checkout.json", 8192))
    started = start.pop("started")
    records, pending = collect(ROOT, start)
    write(directory, BUNDLE, dict(schema_version="assurance-quality/v1", source=start,
                                  started=started, ended=lanes.utc(), stable=now == start,
                                  records=records, pending=pending, execution_authorization=False))


if __name__ == "__main__":
    main(sys.argv[1])
