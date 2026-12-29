"""Local, bounded reads. Neither refs nor local paths become report strings."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import PurePosixPath
import re
import stat
import subprocess
import threading

MAX_REPORT = 262144
SHA = re.compile("[0-9a-f]{40}")
DIGEST = re.compile("[0-9a-f]{64}")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":")).encode("ascii")


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else canonical(value)).hexdigest()


def decode(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("DUPLICATE_FIELD")
        return obj
    if len(raw) > MAX_REPORT:
        raise ValueError("REPORT_LIMIT")
    return json.loads(raw, object_pairs_hook=unique)


def read(root, name, limit=2_000_000):
    rel = PurePosixPath(name)
    if rel.is_absolute() or ".." in rel.parts or "\\" in name or str(rel) != name:
        raise ValueError("INVALID_INPUT")
    path = root
    for part in rel.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError("SYMBOLIC_INPUT")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
        raise ValueError("INPUT_LIMIT")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
        if len(data) != info.st_size or not os.path.samestat(info, os.fstat(stream.fileno())):
            raise ValueError("INPUT_CHANGED")
        return data


def _capture(root, argv, limit, timeout):
    # Drain at most limit+1 bytes even if a diff or version banner is enormous.
    env = {k: os.environ[k] for k in ("PATH", "SystemRoot", "PATHEXT") if k in os.environ}
    env.update(LC_ALL="C", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1")
    proc = subprocess.Popen(argv, cwd=root, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    data = []

    def collect():
        with proc.stdout:
            data.append(proc.stdout.read(limit + 1))

    reader = threading.Thread(target=collect, daemon=True)
    reader.start()
    try:
        reader.join(timeout)
        if reader.is_alive() or not data or len(data[0]) > limit or proc.wait(timeout=0.5):
            raise ValueError("LOCAL_READ_FAILED")
        return data[0]
    except subprocess.TimeoutExpired:
        raise ValueError("LOCAL_TIMEOUT") from None
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=1)


def git(root, *args, limit=131072):
    return _capture(root, ["git", "--no-pager", "-c", "core.fsmonitor=false",
                           "-c", "core.hooksPath=" + os.devnull, *args], limit, 4)


def resolve(root, ref):
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./-]{0,159}(?:~[0-9]{1,4})?", ref)
            or ".." in ref or "//" in ref):
        raise ValueError("REF_UNKNOWN")
    def oid(suffix):
        result = git(root, "rev-parse", "--verify", "--end-of-options",
                     suffix, limit=64).strip().decode("ascii")
        if not SHA.fullmatch(result):
            raise ValueError("REF_UNKNOWN")
        return result
    commit = oid(ref + "^{commit}")
    return commit, oid(commit + "^{tree}")


ERRORS = (ValueError, TypeError, RuntimeError, OSError, KeyError, ImportError,
          IndexError, AttributeError, OverflowError, subprocess.SubprocessError)


def workspace(root, candidate="HEAD", base=None):
    result = dict(candidate_commit=None, candidate_tree=None, base_commit=None, base_tree=None,
                  checkout="UNKNOWN", workspace_state="UNKNOWN", untracked=None, ignored=None,
                  shallow=None, repository="UNKNOWN")
    try:
        if git(root, "rev-parse", "--show-prefix").strip():
            return result
        head, tree = resolve(root, "HEAD")
        result["repository"] = "local-root"
        commit, tree = (head, tree) if candidate == "HEAD" else resolve(root, candidate)
        result.update(candidate_commit=commit, candidate_tree=tree,
                      checkout="MATCH" if commit == head else "MISMATCH")
        if base:
            try:
                result["base_commit"], result["base_tree"] = resolve(root, base)
            except ERRORS:
                pass
        result["shallow"] = git(root, "rev-parse", "--is-shallow-repository").strip() != b"false"
        rows = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=normal",
                   "--ignored=matching", "--ignore-submodules=none", "--no-renames").split(b"\0")
        result.update(ignored=any(r.startswith(b"!! ") for r in rows),
                      untracked=any(r.startswith(b"?? ") for r in rows),
                      workspace_state="DIRTY" if any(r and not r.startswith(b"!! ") for r in rows)
                      else "CLEAN")
    except ERRORS:
        pass
    return result


def version(root, tool):
    # Never run package managers, scanners or device clients to answer Doctor.
    args = {"node": ["node", "--version"], "git": ["git", "--version"],
            "task": ["task", "--version"]}
    if tool not in args:
        return None
    try:
        raw = _capture(root, args[tool], 512, 1)
        match = re.search(rb"\b[vV]?([0-9]{1,4}(?:\.[0-9]{1,5}){1,3})\b", raw)
        return match[1].decode() if match else None
    except ERRORS:
        return None
