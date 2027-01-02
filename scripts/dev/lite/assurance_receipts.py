"""Original validation evidence. This module has no runner or authorization API."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import os
import re
import secrets

from assurance_catalog import CI, LANES, REGISTRIES, TASKS
from assurance_source import SHA, canonical, decode, digest, read

VERSION = "assurance-lane-receipt/v1"
REPO = "dexter-lab-ctrl/pocket-lab-lite"
DOMAIN = ".pocketlab-dev/validation"
LIMIT = 16384
MAX_RUNS = 96
MAX_CHECKOUTS = 32
RUN = re.compile("[0-9a-f]{24}")
COUNTS = ("selected", "required", "passed", "failed", "skipped", "blocked")
SCHEMA = "contracts/assurance/lane-receipt.schema.json"


def require(ok):
    if not ok:
        raise ValueError("LANE_RECEIPT_INVALID")


def source_observation_digest(commit, tree, generated_at=None):
    """Bind invocation metadata to the exact checkout without serializing it into docs."""
    require(isinstance(commit, str) and SHA.fullmatch(commit))
    require(isinstance(tree, str) and SHA.fullmatch(tree))
    require(generated_at is None or (isinstance(generated_at, str) and 0 < len(generated_at) <= 64))
    return digest({"commit": commit, "tree": tree, "generated_at": generated_at})


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def stamp(value):
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def route(key):
    # The catalog owns the routes. No command from a receipt is ever evaluated.
    for row in LANES:
        if row.id != key:
            continue
        if key in ("docs", "full"):
            return row, "aggregate"
        if key in ("registry", "isolated", "negative"):
            return row, "redaction" if key == "negative" else key
        if (key in ("backend", "events", "assurance", "trust", "migration") or
                row.task.startswith("lite:dev:assurance:") and row.task.endswith(":regression")):
            return row, "pytest"
    raise ValueError("LANE_UNSUPPORTED")


def definitions(root):
    # The Git tree binds the remaining test files and implementation.
    paths = (*TASKS, *REGISTRIES, CI, SCHEMA, "scripts/dev/lite/assurance_catalog.py",
             "scripts/dev/lite/assurance_receipts.py", "contracts/dev-storage/policy.json",
             "contracts/dev-storage/producer-registry.json", "requirements-dev.txt", "package-lock.json")
    return digest({path: digest(read(root, path, 8_000_000)) for path in paths})


def outcome(start, result):
    code = result["exit_code"]
    if code < 0 or code in (130, 143) or (code == 2 and start["mode"] == "pytest"):
        return "CANCELLED", "INTERRUPTED"
    if code == 2 and start["mode"] == "isolated":
        return "BLOCKED", "OWNER_BLOCKED"
    if code or result["failed"]:
        return "FAILED", "PROCESS_FAILED"
    if not start["clean"] or not result["stable"]:
        return "INCOMPATIBLE", "SOURCE_CHANGED"
    if (not result["required"] or result["passed"] != result["required"]
            or result["selected"] != result["required"] or result["cleanup"] == "INCOMPLETE"):
        return "PARTIAL", "SCOPE_INCOMPLETE"
    return "VERIFIED", "COMPLETE"


def seal(start, result):
    status, reason = outcome(start, result)
    identity = digest({k: start[k] for k in (
        "repository", "owner", "lane", "scope", "candidate", "tree", "checkout",
        "class", "run", "attempt", "provider")})
    body = dict(schema_version=VERSION, start=start, result=result, start_digest=digest(start),
                result_digest=digest(result), identity=identity, status=status, reason=reason,
                expires_at=None, artifact=None, execution_authorization=False)
    return {**body, "digest": digest(body)}


def verify(root, receipt, start, result, member, *, as_of, definition):
    """Verify the closed projection *and* its original members, within a known owner."""
    from assurance_plan import schema
    require(len(canonical(receipt)) <= LIMIT and len(canonical(member)) <= LIMIT)
    schema(root, "lane-receipt", receipt)
    require(canonical(receipt) == canonical(seal(start, result)))
    lane, mode = route(start["lane"])
    require((lane.task, lane.scope, mode) == (start["task"], start["scope"], start["mode"]))
    require(start["definition"] == definition and result["start_digest"] == digest(start))
    require(stamp(start["started"]) <= stamp(result["ended"]) <= stamp(as_of))
    require(all(type(result[k]) is int for k in (*COUNTS, "exit_code")))
    require(type(start["attempt"]) is int and type(receipt["execution_authorization"]) is bool)
    require(result["selected"] == sum(result[k] for k in COUNTS[2:]))
    require(result["member"] == digest(member))
    require(set(member) == {"run", "mode", "inventory", "report", "cleanup", *COUNTS})
    require(member["run"] == start["run"] and member["mode"] == mode)
    require(re.fullmatch("[0-9a-f]{64}", member["report"]))
    require(all(canonical(result[k]) == canonical(member[k]) for k in (*COUNTS, "inventory", "cleanup")))
    if mode != "isolated":
        require(result["cleanup"] == "ORIGINAL_OWNER")
    else:
        require(result["cleanup"] in ("VERIFIED", "INCOMPLETE"))
    if mode not in ("pytest", "isolated") and lane.id != "full":
        require(result["required"] == 1 and result["inventory"] == digest([lane.task, definition]))
        require(member["report"] == digest([start["run"], lane.task, definition, result["exit_code"]]))
    exact = (start["candidate"], start["tree"]) == (start["checkout"], start["checkout_tree"])
    require(exact == (start["class"] == "EXACT_CANDIDATE"))
    provider = start["provider"]
    if provider is None:
        require(exact and start["base"] is None and start["attempt"] == 1)
    else:
        require(type(provider["attempt"]) is int and provider["attempt"] == start["attempt"])
        require(exact or (provider["event"] == "pull_request" and start["base"]))
    return receipt


@contextmanager
def bucket(root, commit, *, create=False):
    """Keep small original members with existing validation evidence, never scratch."""
    from dev_storage_fs import absolute_dir, relative_dir
    require(SHA.fullmatch(commit))
    with absolute_dir(root) as repo, relative_dir(repo, ".pocketlab-dev", create=create) as dev:
        for fd in (repo, dev):
            info = os.fstat(fd)
            require(info.st_uid == os.geteuid() and not info.st_mode & 0o022)
        with relative_dir(dev, "validation", create=create) as validation:
            info = os.fstat(validation)
            require(info.st_uid == os.geteuid() and not info.st_mode & 0o022)
            with relative_dir(validation, "lane-receipts", create=create, private=True) as index:
                if create:
                    from dev_storage_receipts import lock
                    # Bound new checkout partitions too. Never walk historical
                    # receipt trees, reclaim them or change a reservation here.
                    with lock(index):
                        names = set()
                        with os.scandir(index) as entries:
                            for item in entries:
                                require(len(names) < MAX_CHECKOUTS and SHA.fullmatch(item.name)
                                        and item.is_dir(follow_symlinks=False))
                                names.add(item.name)
                        require(commit in names or len(names) < MAX_CHECKOUTS)
                        if commit not in names:
                            os.mkdir(commit, mode=0o700, dir_fd=index)
                            os.fsync(index)
                with relative_dir(index, commit, private=True) as fd:
                    yield fd


def keys(fd):
    rows = []
    with os.scandir(fd) as entries:
        for entry in entries:
            require(len(rows) < MAX_RUNS and RUN.fullmatch(entry.name))
            rows.append(entry.name)
    return sorted(rows)


def binding(fd, key):
    info = os.fstat(fd)
    return digest([info.st_dev, info.st_ino, info.st_uid, key])


def store(fd, name, value):
    from dev_storage_receipts import atomic_bytes
    atomic_bytes(fd, name + ".json", canonical(value), limit=LIMIT)


def load(fd, name):
    from dev_storage_fs import read_bounded
    raw = read_bounded(fd, name + ".json", LIMIT)
    value = decode(raw)
    require(raw == canonical(value) and isinstance(value, dict))
    return value


def begin(root, facts):
    from dev_storage_fs import relative_dir
    from dev_storage_receipts import lock
    with bucket(root, facts["checkout"], create=True) as parent, lock(parent):
        require(len(keys(parent)) < MAX_RUNS)
        key = secrets.token_hex(12)
        os.mkdir(key, mode=0o700, dir_fd=parent)
        os.fsync(parent)
        with relative_dir(parent, key, private=True) as fd:
            start = dict(facts, run=key, custody=binding(fd, key), started=utc())
            store(fd, "start", start)
            return start


@contextmanager
def opened(root, commit, key):
    from dev_storage_fs import relative_dir
    require(RUN.fullmatch(key))
    with bucket(root, commit) as parent, relative_dir(parent, key, private=True) as fd:
        start = load(fd, "start")
        require(start["run"] == key and start["checkout"] == commit and start["custody"] == binding(fd, key))
        yield fd, start


def finish(root, start, code, stable, member):
    with opened(root, start["checkout"], start["run"]) as (fd, observed):
        require(canonical(start) == canonical(observed))
        store(fd, "member", member)
        result = {k: member[k] for k in (*COUNTS, "inventory", "cleanup")}
        result.update(start_digest=digest(start), ended=utc(), stable=stable, exit_code=code,
                      member=digest(member))
        store(fd, "result", result)
        receipt = seal(start, result)
        verify(root, receipt, start, result, member, as_of=utc(), definition=start["definition"])
        store(fd, "receipt", receipt)
        return receipt


def original(root, commit, key, as_of, definition):
    with opened(root, commit, key) as (fd, start):
        result, member = load(fd, "result"), load(fd, "member")
        receipt = verify(root, load(fd, "receipt"), start, result, member,
                         as_of=as_of, definition=definition)
        return receipt, member
